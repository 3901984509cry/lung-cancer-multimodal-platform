"""Module registration and safe dispatch for the platform shell."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from common.contracts import (
    create_error_result,
    validate_request,
    validate_result,
)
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
        context = context or {}
        if not isinstance(request, dict):
            return create_error_result(
                "unknown",
                "unknown",
                "invalid_input",
                "INVALID_REQUEST",
                "请求必须是 JSON 对象。",
            )

        request_id = str(request.get("request_id", "unknown"))
        module_id = str(request.get("module_id", "unknown"))
        request_error = validate_request(request, context.get("workspace_dir"))
        if request_error:
            return create_error_result(
                request_id,
                module_id,
                "invalid_input",
                "INVALID_REQUEST",
                request_error,
            )

        definition = self._definitions.get(module_id)
        if definition is None:
            return create_error_result(
                request_id,
                module_id,
                "invalid_input",
                "UNKNOWN_MODULE",
                f"未知模块：{module_id}",
            )

        if not definition.online:
            return create_error_result(
                request_id,
                module_id,
                "module_not_ready",
                "OFFLINE_MODULE",
                "该方向当前属于离线训练/评估，不支持单病例在线推理。",
            )

        adapter = self._adapters.get(module_id)
        if definition.status != "ready" or adapter is None:
            return create_error_result(
                request_id,
                module_id,
                "module_not_ready",
                "MODULE_NOT_READY",
                "模块尚未完成资产核验和集成验收。",
            )

        try:
            result = adapter(request, context)
        except Exception:
            logger = context.get("logger")
            if logger is not None:
                logger.exception(
                    "Module execution failed",
                    extra={"request_id": request_id, "module_id": module_id},
                )
            return create_error_result(
                request_id,
                module_id,
                "inference_error",
                "MODULE_EXECUTION_FAILED",
                "模块运行失败，请根据任务编号检查服务日志。",
                retryable=True,
            )

        try:
            require_artifacts_exist = (
                isinstance(result, dict) and result.get("status") == "ok"
            )
            validate_result(
                result,
                output_dir=context.get("output_dir"),
                require_artifacts_exist=require_artifacts_exist,
            )
            if result["request_id"] != request_id or result["module_id"] != module_id:
                raise ValueError("Adapter result identifiers do not match the request")
            return result
        except ValueError as exc:
            logger = context.get("logger")
            if logger is not None:
                logger.exception(
                    "Module returned an invalid contract",
                    extra={"request_id": request_id, "module_id": module_id},
                )
            return create_error_result(
                request_id,
                module_id,
                "inference_error",
                "ADAPTER_CONTRACT_ERROR",
                f"模块输出未通过统一契约校验：{exc}",
                retryable=False,
            )


def create_default_registry() -> ModuleRegistry:
    return ModuleRegistry(MODULE_DEFINITIONS)
