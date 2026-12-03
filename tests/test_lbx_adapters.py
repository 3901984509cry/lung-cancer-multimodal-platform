"""Contract tests for the two blocked research adapters."""

import tempfile
import unittest
from pathlib import Path

from common.contracts import SCHEMA_VERSION, validate_result
from common.registry import create_default_registry
from modules.explainable_screening import adapter as screening
from modules.multimodal_prognosis import adapter as prognosis


class LungAdapterTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.workspace = Path(temp_dir.name)
        self.context = {"workspace_dir": self.workspace, "device": "cpu"}

    def request(self, adapter):
        manifest = adapter.get_manifest()
        inputs = {}
        input_dir = self.workspace / "input"
        input_dir.mkdir(exist_ok=True)
        for field in manifest["inputs"]:
            name = field["name"]
            file_format = field["accepted_formats"][0]
            sample_path = input_dir / f"{name}{file_format}"
            sample_path.touch()
            inputs[name] = {
                "path": sample_path.relative_to(self.workspace).as_posix(),
                "modality": field["modality"],
                "format": file_format,
                "metadata": {"pair_id": "synthetic-case-01"},
            }
        return {
            "schema_version": SCHEMA_VERSION,
            "request_id": "req-local-test",
            "module_id": manifest["module_id"],
            "inputs": inputs,
            "trace": {"dataset_id": "synthetic-interface", "sample_id": "case-01"},
        }

    def assert_result(self, adapter, request, status, code):
        result = adapter.run(request, self.context)
        validate_result(result)
        self.assertEqual(result["status"], status)
        self.assertEqual(result["error"]["code"], code)
        self.assertEqual(result["module_id"], adapter.get_manifest()["module_id"])
        self.assertEqual(result["request_id"], request["request_id"])
        self.assertIsNone(result["prediction"])
        self.assertEqual(result["artifacts"], [])
        self.assertEqual(result["explanation"]["evidence_level"], "model_output")
        self.assertFalse(result["explanation"]["supports_causal_claim"])
        return result

    def test_manifests_are_blocked_after_initialization(self):
        for adapter in (screening, prognosis):
            with self.subTest(adapter=adapter.__name__):
                self.assertIsNone(adapter.load_model({}))
                self.assertEqual(adapter.get_manifest()["schema_version"], SCHEMA_VERSION)
                self.assertEqual(adapter.get_manifest()["status"], "blocked")

    def test_normal_request_reports_missing_assets_and_provenance(self):
        for adapter in (screening, prognosis):
            with self.subTest(adapter=adapter.__name__):
                result = self.assert_result(
                    adapter, self.request(adapter), "missing_asset", "MODEL_ASSETS_UNVERIFIED"
                )
                provenance = result["provenance"]
                self.assertEqual(provenance["input_source"], "synthetic-interface")
                self.assertEqual(provenance["input_sample_id"], "case-01")
                self.assertEqual(provenance["device"], "cpu")
                self.assertEqual(provenance["weights_sha256"], "unknown")
                self.assertEqual(provenance["model_name"], adapter.get_manifest()["model"]["name"])

    def test_missing_modality(self):
        for adapter in (screening, prognosis):
            with self.subTest(adapter=adapter.__name__):
                request = self.request(adapter)
                request["inputs"].pop(next(iter(request["inputs"])))
                self.assert_result(adapter, request, "invalid_input", "MISSING_REQUIRED_INPUT")

    def test_wrong_modality_tag(self):
        request = self.request(screening)
        request["inputs"]["gene_expression"]["modality"] = "methylation"
        self.assert_result(screening, request, "invalid_input", "INVALID_INPUT_MODALITY")

    def test_format_and_suffix_must_agree(self):
        request = self.request(screening)
        request["inputs"]["gene_expression"]["path"] = "input/genes.tsv"
        self.assert_result(screening, request, "invalid_input", "UNSUPPORTED_INPUT_FORMAT")

    def test_invalid_options(self):
        for adapter in (screening, prognosis):
            with self.subTest(adapter=adapter.__name__):
                request = self.request(adapter)
                request["options"] = {"confidence": True}
                self.assert_result(adapter, request, "invalid_input", "UNSUPPORTED_OPTIONS")

    def test_missing_input_file(self):
        request = self.request(screening)
        request["inputs"]["gene_expression"]["path"] = "input/missing.csv"
        self.assert_result(screening, request, "invalid_input", "INVALID_INPUT_PATH")

    def test_input_requires_task_relative_path(self):
        request = self.request(screening)
        input_entry = request["inputs"]["gene_expression"]
        absolute_input = self.workspace / input_entry["path"]
        for invalid_path in (str(absolute_input), "input/../gene_expression.csv"):
            with self.subTest(path=invalid_path):
                input_entry["path"] = invalid_path
                self.assert_result(screening, request, "invalid_input", "INVALID_INPUT_PATH")

    def test_missing_pair_id(self):
        request = self.request(prognosis)
        request["inputs"]["genomics_features"].pop("metadata")
        self.assert_result(prognosis, request, "invalid_input", "MISSING_PAIR_ID")

    def test_mismatched_pair_ids(self):
        request = self.request(prognosis)
        request["inputs"]["genomics_features"]["metadata"]["pair_id"] = "other-case"
        self.assert_result(prognosis, request, "invalid_input", "CASE_PAIR_MISMATCH")

    def test_default_registry_does_not_dispatch_blocked_adapters(self):
        registry = create_default_registry()
        for adapter in (screening, prognosis):
            request = self.request(adapter)
            registry.register_adapter(request["module_id"], adapter.run)
            result = registry.execute(request, self.context)
            self.assertEqual(result["status"], "module_not_ready")
        self.assertEqual(registry.online_ready(), [])
