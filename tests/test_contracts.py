from __future__ import annotations

import json
import unittest

from common.contracts import create_error_result, validate_result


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


if __name__ == "__main__":
    unittest.main()
