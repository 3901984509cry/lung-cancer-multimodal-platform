"""Geometry and pairing checks for PET/CT volumes.

This module deliberately does not resample images: until the acquisition and
label-generation protocol is fixed, silently resampling can change the target.
It provides metadata-only checks that can be used before model integration.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose
from typing import Sequence


@dataclass(frozen=True)
class VolumeGeometry:
    """Physical image geometry in NIfTI/DICOM-style world coordinates."""

    shape: tuple[int, int, int]
    spacing_mm: tuple[float, float, float]
    origin_mm: tuple[float, float, float]
    direction: tuple[tuple[float, float, float], ...]
    orientation: str


def _finite_tuple(values: Sequence[float], size: int, name: str) -> tuple[float, ...]:
    if len(values) != size:
        raise ValueError(f"{name} must contain {size} values")
    result = tuple(float(value) for value in values)
    if any(not (value == value and abs(value) != float("inf")) for value in result):
        raise ValueError(f"{name} must contain finite values")
    return result


def validate_geometry(geometry: VolumeGeometry) -> None:
    if len(geometry.shape) != 3 or any(int(n) <= 0 for n in geometry.shape):
        raise ValueError("shape must contain three positive dimensions")
    spacing = _finite_tuple(geometry.spacing_mm, 3, "spacing_mm")
    if any(value <= 0 for value in spacing):
        raise ValueError("spacing_mm values must be positive")
    _finite_tuple(geometry.origin_mm, 3, "origin_mm")
    if len(geometry.direction) != 3 or any(len(row) != 3 for row in geometry.direction):
        raise ValueError("direction must be a 3x3 matrix")
    for row in geometry.direction:
        _finite_tuple(row, 3, "direction row")
    if not geometry.orientation or len(geometry.orientation) != 3:
        raise ValueError("orientation must be a three-axis code such as RAS or LPS")


def same_patient_pair(ct_id: str, pet_id: str) -> bool:
    """Require explicit same-study/case identity supplied by the caller."""
    return bool(ct_id and pet_id and ct_id == pet_id)


def compare_geometries(
    ct: VolumeGeometry,
    pet: VolumeGeometry,
    *,
    spacing_tolerance_mm: float = 1e-3,
    origin_tolerance_mm: float = 1e-2,
    direction_tolerance: float = 1e-4,
) -> list[str]:
    """Return geometry mismatches; empty means metadata are grid-compatible."""
    validate_geometry(ct)
    validate_geometry(pet)
    issues: list[str] = []
    if ct.shape != pet.shape:
        issues.append("shape mismatch")
    if ct.orientation != pet.orientation:
        issues.append("orientation mismatch")
    if any(abs(a - b) > spacing_tolerance_mm for a, b in zip(ct.spacing_mm, pet.spacing_mm)):
        issues.append("spacing mismatch")
    if any(abs(a - b) > origin_tolerance_mm for a, b in zip(ct.origin_mm, pet.origin_mm)):
        issues.append("origin mismatch")
    if any(
        not isclose(a, b, abs_tol=direction_tolerance, rel_tol=0.0)
        for row_a, row_b in zip(ct.direction, pet.direction)
        for a, b in zip(row_a, row_b)
    ):
        issues.append("direction mismatch")
    return issues


def validate_label_values(values: Sequence[int], allowed_labels: set[int]) -> None:
    """Reject masks containing labels not declared by the task protocol."""
    observed = {int(value) for value in values}
    unexpected = observed - allowed_labels
    if unexpected:
        raise ValueError(f"unexpected segmentation labels: {sorted(unexpected)}")
