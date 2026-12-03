"""2.5D PET/CT fusion model inspired by the paper (not exact Swin replication)."""
from __future__ import annotations

import torch
from torch import nn


class ResidualBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, stride: int = 1):
        super().__init__()
        self.body = nn.Sequential(nn.Conv2d(in_channels, out_channels, 3, stride, 1, bias=False), nn.BatchNorm2d(out_channels), nn.GELU(), nn.Conv2d(out_channels, out_channels, 3, padding=1, bias=False), nn.BatchNorm2d(out_channels))
        self.skip = nn.Identity() if in_channels == out_channels and stride == 1 else nn.Sequential(nn.Conv2d(in_channels, out_channels, 1, stride, bias=False), nn.BatchNorm2d(out_channels))
        self.act = nn.GELU()

    def forward(self, x):
        return self.act(self.body(x) + self.skip(x))


class Encoder(nn.Module):
    def __init__(self, in_channels: int, widths: tuple[int, ...]):
        super().__init__()
        self.stages = nn.ModuleList()
        prev = in_channels
        for i, width in enumerate(widths):
            self.stages.append(ResidualBlock(prev, width, 1 if i == 0 else 2))
            prev = width

    def forward(self, x):
        features = []
        for stage in self.stages:
            x = stage(x)
            features.append(x)
        return features


class AttentionGate(nn.Module):
    def __init__(self, channels: int):
        super().__init__()
        self.gate = nn.Sequential(nn.Conv2d(channels * 2, channels, 1), nn.Sigmoid())

    def forward(self, skip, decoder):
        return skip * self.gate(torch.cat((skip, decoder), dim=1))


class PETCTFusionNet(nn.Module):
    """Binary lesion segmenter, input (N,2,H,W), channels PET then CT."""
    def __init__(self, fusion: str = "hyper", widths: tuple[int, ...] = (24, 48, 96, 192)):
        super().__init__()
        if fusion not in {"pet", "ct", "early", "late", "hyper"}:
            raise ValueError("fusion must be pet, ct, early, late, or hyper")
        self.fusion, self.widths = fusion, widths
        if fusion in {"pet", "ct"}:
            self.encoder = Encoder(1, widths)
        elif fusion == "early":
            self.encoder = Encoder(2, widths)
        else:
            self.pet_encoder, self.ct_encoder = Encoder(1, widths), Encoder(1, widths)
            self.fuse = nn.ModuleList([nn.Conv2d(w * 2, w, 1) for w in widths])
            if fusion == "hyper":
                self.cross = nn.ModuleList([nn.MultiheadAttention(w, 4 if w % 4 == 0 else 1, batch_first=True) for w in widths])
        self.up, self.attn, self.dec = nn.ModuleList(), nn.ModuleList(), nn.ModuleList()
        for i in range(len(widths) - 1, 0, -1):
            self.up.append(nn.Conv2d(widths[i], widths[i - 1], 1))
            self.attn.append(AttentionGate(widths[i - 1]))
            self.dec.append(ResidualBlock(widths[i - 1] * 2, widths[i - 1]))
        self.head = nn.Conv2d(widths[0], 1, 1)

    def _features(self, x):
        if self.fusion in {"pet", "ct"}:
            i = 0 if self.fusion == "pet" else 1
            return self.encoder(x[:, i:i + 1])
        if self.fusion == "early":
            return self.encoder(x)
        pet, ct = self.pet_encoder(x[:, :1]), self.ct_encoder(x[:, 1:2])
        result = []
        for i, (p, c) in enumerate(zip(pet, ct)):
            if self.fusion == "hyper":
                n, ch, h, w = p.shape
                pt, ctok = p.flatten(2).transpose(1, 2), c.flatten(2).transpose(1, 2)
                pa, _ = self.cross[i](pt, ctok, ctok, need_weights=False)
                ca, _ = self.cross[i](ctok, pt, pt, need_weights=False)
                p = (pt + pa).transpose(1, 2).reshape(n, ch, h, w)
                c = (ctok + ca).transpose(1, 2).reshape(n, ch, h, w)
            result.append(self.fuse[i](torch.cat((p, c), dim=1)))
        return result

    def forward(self, x):
        if x.ndim != 4 or x.shape[1] != 2:
            raise ValueError("input shape must be (N,2,H,W), channel order PET,CT")
        features = self._features(x)
        value = features[-1]
        for i, (up, gate, dec) in enumerate(zip(self.up, self.attn, self.dec)):
            skip = features[-2 - i]
            value = nn.functional.interpolate(up(value), size=skip.shape[-2:], mode="bilinear", align_corners=False)
            value = dec(torch.cat((gate(skip, value), value), dim=1))
        return self.head(value)


def dice_focal_loss(logits, target, alpha: float = 0.25, gamma: float = 2.0, smooth: float = 1.0):
    target = target.float()
    probs = torch.sigmoid(logits)
    dims = tuple(range(1, probs.ndim))
    dice = 1 - ((2 * (probs * target).sum(dims) + smooth) / (probs.sum(dims) + target.sum(dims) + smooth)).mean()
    bce = nn.functional.binary_cross_entropy_with_logits(logits, target, reduction="none")
    focal = (alpha * (1 - torch.exp(-bce)).pow(gamma) * bce).mean()
    return dice + focal
