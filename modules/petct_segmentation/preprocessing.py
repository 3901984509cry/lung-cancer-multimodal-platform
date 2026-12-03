"""Paper-guided 2.5D preprocessing utilities with explicit assumptions."""
from __future__ import annotations

import numpy as np


def ct_window_hu(ct_hu: np.ndarray, width: float = 1500.0, level: float = -550.0) -> np.ndarray:
    low, high = level - width / 2, level + width / 2
    return np.clip((ct_hu.astype(np.float32) - low) / (high - low), 0.0, 1.0)


def normalize_pet_suv(pet_suv: np.ndarray, upper: float | None = None) -> np.ndarray:
    """Map nonnegative SUV to [0,1]; clipping upper bound must be recorded."""
    values = np.maximum(pet_suv.astype(np.float32), 0.0)
    scale = float(upper if upper is not None else values.max(initial=0.0))
    if scale <= 0:
        return np.zeros_like(values)
    return np.clip(values / scale, 0.0, 1.0)


def make_binary_mask(ct_hu: np.ndarray, xml_box_mask: np.ndarray, *, hu_min: float = -200.0, hu_max: float = 300.0) -> np.ndarray:
    """Approximate paper's HU+XML-box label construction; values are assumptions.

    This is a training-label proposal, never a model prediction or clinical GT.
    The current paper copy does not specify these thresholds or morphology.
    """
    if ct_hu.shape != xml_box_mask.shape:
        raise ValueError("CT and XML box mask must be on the same voxel grid")
    return ((ct_hu >= hu_min) & (ct_hu <= hu_max) & (xml_box_mask > 0)).astype(np.uint8)


def make_2p5d_groups(volume: np.ndarray, depth: int = 32, stride: int = 1) -> np.ndarray:
    """Slice groups (D,H,W), zero padding at volume end; output N,D,H,W."""
    if volume.ndim != 3 or depth <= 0 or stride <= 0:
        raise ValueError("volume must be 3D; depth and stride must be positive")
    groups = []
    for start in range(0, volume.shape[0], stride):
        chunk = volume[start:start + depth]
        if len(chunk) < depth:
            chunk = np.concatenate((chunk, np.zeros((depth - len(chunk), *volume.shape[1:]), dtype=volume.dtype)))
        groups.append(chunk)
    return np.stack(groups)


def resize_slices(volume: np.ndarray, size: tuple[int, int] = (256, 256), *, is_label: bool = False) -> np.ndarray:
    """Resize in-plane only; labels use nearest neighbor, images bilinear."""
    try:
        import torch
        import torch.nn.functional as F
    except ImportError as exc:
        raise RuntimeError("PyTorch is required for slice resizing") from exc
    tensor = torch.as_tensor(volume, dtype=torch.float32).unsqueeze(1)
    mode = "nearest" if is_label else "bilinear"
    kwargs = {} if is_label else {"align_corners": False}
    out = F.interpolate(tensor, size=size, mode=mode, **kwargs).squeeze(1)
    return out.round().to(torch.uint8).cpu().numpy() if is_label else out.cpu().numpy()
