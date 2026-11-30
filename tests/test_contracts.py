from __future__ import annotations

import json
import unittest

from common.contracts import (
    create_error_result,
    create_request,
    create_success_result,
    validate_request,
    validate_result,
)


class ContractTests(unittest.TestCase):
    def test_error_result_matches_shared_schema(self) -> None:
        result = create_error_result(
            "req-1",
            "virtual_staining",
            "module_not_ready",
            "MODULE_NOT_READY",
            "模块尚未验收。",
        )
        validate_result(result)
        self.assertEqual(result["status"], "module_not_ready")
        self.assertFalse(result["explanation"]["supports_causal_claim"])
        json.dumps(result, allow_nan=False)

    def test_unknown_status_is_rejected(self) -> None:
        result = create_error_result(
            "req-1",
            "virtual_staining",
            "module_not_ready",
            "MODULE_NOT_READY",
            "模块尚未验收。",
        )
        result["status"] = "success"
        with self.assertRaisesRegex(ValueError, "Unsupported result status"):
            validate_result(result)

    def test_non_json_values_are_rejected(self) -> None:
        result = create_error_result(
            "req-1",
            "virtual_staining",
            "module_not_ready",
            "MODULE_NOT_READY",
            "模块尚未验收。",
        )
        result["provenance"]["duration_ms"] = float("nan")
        with self.assertRaisesRegex(ValueError, "JSON serializable"):
            validate_result(result)

    def test_success_helper_populates_provenance_and_is_json_safe(self) -> None:
        result = create_success_result(
            "req-2",
            "virtual_staining",
            prediction={"label": "demo"},
        )
        validate_result(result)
        self.assertEqual(result["status"], "ok")
        self.assertIn("weights_sha256", result["provenance"])

    def test_request_rejects_absolute_and_traversal_paths(self) -> None:
        request = create_request(
            "virtual_staining",
            inputs={"image": {"path": "..\\secret\\image.png"}},
        )
        self.assertIn("相对路径", validate_request(request, "C:\\task"))

        request["inputs"]["image"]["path"] = "C:\\secret\\image.png"
        self.assertIn("相对路径", validate_request(request, "C:\\task"))

    def test_artifact_must_stay_inside_output_directory(self) -> None:
        result = create_success_result(
            "req-3",
            "virtual_staining",
        )
        result["artifacts"] = [
            {
                "kind": "image",
                "path": "../outside.png",
                "mime_type": "image/png",
                "metadata": {},
            }
        ]
        with self.assertRaisesRegex(ValueError, "relative"):
            validate_result(result)


if __name__ == "__main__":
    unittest.main()
