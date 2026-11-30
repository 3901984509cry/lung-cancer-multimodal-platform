from __future__ import annotations

import unittest

from common.contracts import create_success_result
from common.registry import ModuleRegistry, create_default_registry
from common.runtime import create_task_context, resolve_workspace_path
from modules.catalog import ModuleDefinition


def make_request(module_id: str = "virtual_staining") -> dict:
    return {
        "schema_version": "1.0",
        "request_id": "req-test",
        "module_id": module_id,
        "inputs": {},
        "options": {},
        "trace": {},
    }


class RegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = create_default_registry()

    def test_catalog_includes_five_declared_directions(self) -> None:
        self.assertEqual(len(self.registry.catalog()), 5)
        self.assertEqual(self.registry.online_ready(), [])

    def test_unready_online_module_returns_explicit_status(self) -> None:
        result = self.registry.execute(make_request())
        self.assertEqual(result["status"], "module_not_ready")
        self.assertEqual(result["error"]["code"], "MODULE_NOT_READY")

    def test_offline_direction_is_not_exposed_as_online_inference(self) -> None:
        result = self.registry.execute(make_request("longtail_robustness"))
        self.assertEqual(result["status"], "module_not_ready")
        self.assertEqual(result["error"]["code"], "OFFLINE_MODULE")

    def test_unknown_module_is_rejected(self) -> None:
        result = self.registry.execute(make_request("unknown"))
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["error"]["code"], "UNKNOWN_MODULE")

    def test_malformed_request_is_rejected(self) -> None:
        request = make_request()
        request["inputs"] = []
        result = self.registry.execute(request)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

    def test_non_object_request_is_rejected(self) -> None:
        result = self.registry.execute(None)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

    def test_ready_adapter_receives_request_and_context(self) -> None:
        definition = ModuleDefinition(
            module_id="test_module",
            display_name="测试模块",
            task_type="classification",
            status="ready",
            online=True,
            owner_role="test",
            summary="test",
        )
        registry = ModuleRegistry([definition])

        def adapter(request: dict, context: dict) -> dict:
            self.assertEqual(context["device"], "cpu")
            return create_success_result(
                request["request_id"],
                request["module_id"],
                prediction={"task_type": "classification", "label": "test"},
            )

        registry.register_adapter("test_module", adapter)
        result = registry.execute(
            make_request("test_module"),
            context={"device": "cpu"},
        )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(registry.online_ready(), [definition])

    def test_input_path_cannot_escape_task_workspace(self) -> None:
        definition = ModuleDefinition(
            module_id="test_module",
            display_name="测试模块",
            task_type="classification",
            status="ready",
            online=True,
            owner_role="test",
            summary="test",
        )
        registry = ModuleRegistry([definition])
        registry.register_adapter(
            "test_module",
            lambda request, context: create_success_result(
                request["request_id"], request["module_id"]
            ),
        )
        context = create_task_context("outputs/test", "req-path")
        request = make_request("test_module")
        request["inputs"] = {"image": {"path": "../outside.png"}}
        result = registry.execute(request, context)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

    def test_invalid_adapter_result_is_reported_without_traceback(self) -> None:
        definition = ModuleDefinition(
            module_id="test_module",
            display_name="测试模块",
            task_type="classification",
            status="ready",
            online=True,
            owner_role="test",
            summary="test",
        )
        registry = ModuleRegistry([definition])
        registry.register_adapter("test_module", lambda request, context: {"bad": True})
        result = registry.execute(make_request("test_module"))
        self.assertEqual(result["status"], "inference_error")
        self.assertEqual(result["error"]["code"], "ADAPTER_CONTRACT_ERROR")

    def test_non_object_adapter_result_is_reported_without_traceback(self) -> None:
        definition = ModuleDefinition(
            module_id="test_module",
            display_name="测试模块",
            task_type="classification",
            status="ready",
            online=True,
            owner_role="test",
            summary="test",
        )
        registry = ModuleRegistry([definition])
        registry.register_adapter("test_module", lambda request, context: None)
        result = registry.execute(make_request("test_module"))
        self.assertEqual(result["status"], "inference_error")
        self.assertEqual(result["error"]["code"], "ADAPTER_CONTRACT_ERROR")

    def test_adapter_value_error_is_reported_as_inference_failure(self) -> None:
        definition = ModuleDefinition(
            module_id="test_module",
            display_name="测试模块",
            task_type="classification",
            status="ready",
            online=True,
            owner_role="test",
            summary="test",
        )
        registry = ModuleRegistry([definition])

        def adapter(request: dict, context: dict) -> dict:
            raise ValueError("invalid tensor shape")

        registry.register_adapter("test_module", adapter)
        result = registry.execute(make_request("test_module"))
        self.assertEqual(result["status"], "inference_error")
        self.assertEqual(result["error"]["code"], "MODULE_EXECUTION_FAILED")

    def test_workspace_path_resolver_rejects_traversal(self) -> None:
        context = create_task_context("outputs/test", "req-resolver")
        with self.assertRaisesRegex(ValueError, "相对路径"):
            resolve_workspace_path(context["workspace_dir"], "../outside.txt")


if __name__ == "__main__":
    unittest.main()
