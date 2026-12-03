from __future__ import annotations

import unittest

from modules.petct_segmentation.geometry import (
    VolumeGeometry,
    compare_geometries,
    same_patient_pair,
    validate_geometry,
    validate_label_values,
)


IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def geometry(**updates):
    values = {
        "shape": (64, 64, 32),
        "spacing_mm": (1.0, 1.0, 2.5),
        "origin_mm": (0.0, 0.0, 0.0),
        "direction": IDENTITY,
        "orientation": "RAS",
    }
    values.update(updates)
    return VolumeGeometry(**values)


class GeometryTests(unittest.TestCase):
    def test_identical_grid_has_no_issues(self):
        self.assertEqual(compare_geometries(geometry(), geometry()), [])

    def test_reports_shape_spacing_origin_direction_and_orientation(self):
        other = geometry(
            shape=(64, 64, 31),
            spacing_mm=(1.0, 1.0, 3.0),
            origin_mm=(0.0, 0.0, 1.0),
            direction=((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
            orientation="LPS",
        )
        self.assertEqual(
            compare_geometries(geometry(), other),
            ["shape mismatch", "orientation mismatch", "spacing mismatch", "origin mismatch", "direction mismatch"],
        )

    def test_invalid_spacing_rejected(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            validate_geometry(geometry(spacing_mm=(1.0, 0.0, 2.5)))

    def test_pair_requires_explicit_same_study_identifier(self):
        self.assertTrue(same_patient_pair("study-1", "study-1"))
        self.assertFalse(same_patient_pair("study-1", "study-2"))
        self.assertFalse(same_patient_pair("", ""))

    def test_mask_labels_must_be_declared(self):
        validate_label_values([0, 1], {0, 1})
        with self.assertRaisesRegex(ValueError, "unexpected"):
            validate_label_values([0, 2], {0, 1})


if __name__ == "__main__":
    unittest.main()
