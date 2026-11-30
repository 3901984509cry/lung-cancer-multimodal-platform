from __future__ import annotations

import json
import tempfile
import unittest
import warnings
from pathlib import Path

from app import _stage_uploaded_files, build_app, build_request_from_json, run_task


class AppTests(unittest.TestCase):
    def test_build_request_accepts_contract_payload(self) -> None:
        request = build_request_from_json(
            "virtual_staining",
            json.dumps(
                {
                    "inputs": {"image": {"path": "input/demo.png"}},
                    "options": {"seed": 1},
                    "trace": {"dataset_id": "public-demo"},
                }
            ),
        )
        self.assertEqual(request["schema_version"], "1.0")
        self.assertEqual(request["module_id"], "virtual_staining")
        self.assertEqual(request["inputs"]["image"]["path"], "input/demo.png")

    def test_build_request_rejects_non_object_json(self) -> None:
        with self.assertRaisesRegex(ValueError, "JSON 对象"):
            build_request_from_json("virtual_staining", "[]")

    def test_unready_module_does_not_return_prediction(self) -> None:
        status, result = run_task("virtual_staining", '{"inputs": {}}')
        self.assertIn("module_not_ready", status)
        self.assertEqual(result["status"], "module_not_ready")
        self.assertIsNone(result["prediction"])

    def test_invalid_request_id_is_reported_as_input_error(self) -> None:
        status, result = run_task(
            "virtual_staining",
            json.dumps({"request_id": 123, "inputs": {}}),
        )
        self.assertIn("invalid_input", status)
        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

    def test_uploads_are_copied_to_isolated_input_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source"
            destination = root / "task" / "input"
            source.mkdir()
            destination.mkdir(parents=True)
            source_file = source / "scan.nii.gz"
            source_file.write_bytes(b"demo")

            _stage_uploaded_files([str(source_file)], destination)

            self.assertEqual((destination / "scan.nii.gz").read_bytes(), b"demo")

    def test_gradio_app_can_be_built_without_launching(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)
            app = build_app()
        self.assertIsNotNone(app)


if __name__ == "__main__":
    unittest.main()
