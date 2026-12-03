"""Patient-volume training loop for prepared NumPy 2.5D groups."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from modules.petct_segmentation.model import PETCTFusionNet, dice_focal_loss


def train(data_dir: Path, output: Path, *, fusion: str = "hyper", epochs: int = 20, batch_size: int = 2, device: str = "cpu"):
    """Train on npz files with pet, ct, mask arrays shaped (N,H,W).

    Split patients before creating these files. Do not split adjacent slices
    across train/validation/test. Metadata/affines remain in a sidecar manifest.
    """
    records = sorted(data_dir.glob("*.npz"))
    if not records:
        raise FileNotFoundError(f"No prepared patient .npz files under {data_dir}")
    xs, ys = [], []
    for file in records:
        with np.load(file, allow_pickle=False) as item:
            pet, ct, mask = item["pet"], item["ct"], item["mask"]
        if pet.shape != ct.shape or pet.shape != mask.shape or pet.ndim != 3:
            raise ValueError(f"Invalid volume arrays in {file.name}")
        xs.append(np.stack((pet, ct), axis=1))
        ys.append(mask[:, None])
    x = torch.from_numpy(np.concatenate(xs).astype("float32"))
    y = torch.from_numpy(np.concatenate(ys).astype("float32"))
    loader = DataLoader(TensorDataset(x, y), batch_size=batch_size, shuffle=True)
    model = PETCTFusionNet(fusion=fusion).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-4)
    for epoch in range(epochs):
        model.train()
        total = 0.0
        for images, masks in loader:
            images, masks = images.to(device), masks.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = dice_focal_loss(model(images), masks)
            loss.backward()
            optimizer.step()
            total += float(loss.detach())
        print(f"epoch={epoch + 1} loss={total / max(len(loader), 1):.6f}")
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state": model.cpu().state_dict(), "fusion": fusion, "widths": model.widths, "epochs": epochs}, output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fusion", choices=["pet", "ct", "early", "late", "hyper"], default="hyper")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()
    train(args.data_dir, args.output, fusion=args.fusion, epochs=args.epochs, batch_size=args.batch_size, device=args.device)


if __name__ == "__main__":
    main()
