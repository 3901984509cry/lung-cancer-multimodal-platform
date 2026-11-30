"""Module registration and safe dispatch for the platform shell."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from common.contracts import SCHEMA_VERSION, create_error_result, validate_result
from modules.catalog import MODULE_DEFINITIONS, ModuleDefinition

Adapter = Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]


class ModuleRegistry:
    def __init__(self, definitions: Iterable[ModuleDefinition]) -> None:
        self._definitions = {item.module_id: item for item in definitions}
        if len(self._definitions) == 0:
            raise ValueError("At least one module definition is required")
        self._adapters: dict[str, Adapter] = {}

    def catalog(self) -> list[ModuleDefinition]:
        return list(self._definitions.values())

    def online_ready(self) -> list[ModuleDefinition]:
        return [
            definition
            for module_id, definition in self._definitions.items()
            if definition.online
            and definition.status == "ready"
            and module_id in self._adapters
        ]

    def register_adapter(self, module_id: str, adapter: Adapter) -> None:
        if module_id not in self._definitions:
            raise KeyError(f"Unknown module_id: {module_id}")
        if not callable(adapter):
            raise TypeError("adapter must be callable")
        self._adapters[module_id] = adapter

    def execute(
        self,
        request: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(request, dict):
            result = create_error_result(
                "unknown",
                "unknown",
                "invalid_input",
                "INVALID_REQUEST",
                "请求必须是 JSON 对象。",
            )
            validate_result(result)
            return result

        request_id = str(request.get("request_id", "unknown"))
        module_id = str(request.get("module_id", "unknown"))

        request_error = _validate_request(request)
        if request_error:
            result = create_error_result(
                request_id,
                module_id,
                "invalid_input",
                "INVALID_REQUEST",
                request_error,
            )
            validate_result(result)
            return result

        definition = self._definitions.get(module_id)
        if definition is None:
            result = create_error_result(
                request_id,
                module_id,
                "invalid_input",
                "UNKNOWN_MODULE",
                f"未知模块：{module_id}",
            )
            validate_result(result)
            return result

        if not definition.online:
            result = create_error_result(
                request_id,
                module_id,
                "module_not_ready",
                "OFFLINE_MODULE",
                "该方向当前属于离线训练/评估，不支持单病例在线推理。",
            )
            validate_result(result)
            return result

        adapter = self._adapters.get(module_id)
        if definition.status != "ready" or adapter is None:
            result = create_error_result(
                request_id,
                module_id,
                "module_not_ready",
                "MODULE_NOT_READY",
                "模块尚未完成资产核验和集成验收。",
            )
            validate_result(result)
            return result

        try:
            result = adapter(request, context or {})
            validate_result(result)
            if result["request_id"] != request_id or result["module_id"] != module_id:
                raise ValueError("Adapter result identifiers do not match the request")
            return result
        except Exception:
            logger = (context or {}).get("logger")
            if logger is not None:
                logger.exception(
                    "Module execution failed",
                    extra={"request_id": request_id, "module_id": module_id},
                )
            result = create_error_result(
                request_id,
                module_id,
                "inference_error",
                "MODULE_EXECUTION_FAILED",
                "模块运行失败，请根据任务编号检查服务日志。",
                retryable=True,
            )
            validate_result(result)
            return result


def _validate_request(request: dict[str, Any]) -> str | None:
    if not isinstance(request, dict):
        return "请求必须是 JSON 对象。"
    if request.get("schema_version") != SCHEMA_VERSION:
        return "schema_version 缺失或不受支持。"
    if not isinstance(request.get("request_id"), str) or not request["request_id"]:
        return "request_id 必须是非空字符串。"
    if not isinstance(request.get("module_id"), str) or not request["module_id"]:
        return "module_id 必须是非空字符串。"
    if not isinstance(request.get("inputs"), dict):
        return "inputs 必须是 JSON 对象。"
    if not isinstance(request.get("options", {}), dict):
        return "options 必须是 JSON 对象。"
    if not isinstance(request.get("trace", {}), dict):
        return "trace 必须是 JSON 对象。"
    return None


def create_default_registry() -> ModuleRegistry:
    return ModuleRegistry(MODULE_DEFINITIONS)
