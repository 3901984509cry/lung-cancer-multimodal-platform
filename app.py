"""Gradio entry point for the platform dashboard and integration harness."""

from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path
from typing import Any

import gradio as gr

from common.contracts import create_error_result, create_request, validate_result
from common.registry import ModuleRegistry, create_default_registry
from common.reporting import write_task_report
from common.runtime import create_task_context


STATUS_LABELS = {
    "planned": "待开发",
    "blocked": "受阻",
    "experimental": "实验中",
    "ready": "已验收",
}
PROJECT_ROOT = Path(__file__).resolve().parent
TASK_ROOT = PROJECT_ROOT / "outputs" / "tasks"
LOGGER = logging.getLogger("lung_cancer_platform")


def build_request_from_json(module_id: str, payload_text: str) -> dict[str, Any]:
    """Build a contract request from the generic integration form."""

    if not module_id:
        raise ValueError("请选择模块。")
    try:
        payload = json.loads(payload_text or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError(f"请求 JSON 无法解析：第 {exc.lineno} 行附近有错误。") from exc
    if not isinstance(payload, dict):
        raise ValueError("请求内容必须是 JSON 对象。")

    if "inputs" in payload or "options" in payload or "trace" in payload:
        inputs = payload.get("inputs", {})
        options = payload.get("options", {})
        trace = payload.get("trace", {})
        request_id = payload.get("request_id")
    else:
        inputs = payload
        options = {}
        trace = {}
        request_id = None
    return create_request(
        module_id,
        inputs=inputs,
        options=options,
        trace=trace,
        request_id=request_id,
    )


def run_task(
    module_id: str,
    payload_text: str,
    registry: ModuleRegistry | None = None,
    uploaded_files: list[str] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Execute one request through the shared registry for the UI or tests."""

    status, result, _ = run_task_with_report(
        module_id, payload_text, registry, uploaded_files
    )
    return status, result


def run_task_with_report(
    module_id: str,
    payload_text: str,
    registry: ModuleRegistry | None = None,
    uploaded_files: list[str] | None = None,
) -> tuple[str, dict[str, Any], str | None]:
    """Execute one request and return a downloadable run-record PDF path."""

    registry = registry or create_default_registry()
    try:
        request = build_request_from_json(module_id, payload_text)
    except ValueError as exc:
        result = create_error_result(
            "unknown",
            module_id or "unknown",
            "invalid_input",
            "INVALID_REQUEST",
            str(exc),
        )
        context = create_task_context(TASK_ROOT, result["request_id"], logger=LOGGER)
        report_path = _attach_report(result, context)
        return _status_text(result), result, report_path

    context = create_task_context(
        TASK_ROOT,
        request["request_id"],
        device=os.environ.get("PLATFORM_DEVICE", "cpu"),
        logger=LOGGER,
    )
    try:
        _stage_uploaded_files(uploaded_files or [], context["input_dir"])
    except (OSError, ValueError) as exc:
        result = create_error_result(
            request["request_id"],
            request["module_id"],
            "invalid_input",
            "UPLOAD_STAGING_FAILED",
            f"输入文件暂存失败：{exc}",
        )
        report_path = _attach_report(result, context)
        return _status_text(result), result, report_path
    result = registry.execute(request, context)
    report_path = _attach_report(result, context)
    return _status_text(result), result, report_path


def _attach_report(
    result: dict[str, Any],
    context: dict[str, Any],
) -> str | None:
    output_dir = Path(context["output_dir"])
    try:
        report_path = write_task_report(result, output_dir / "task_report.pdf")
        result["artifacts"].append(
            {
                "kind": "task_report_pdf",
                "path": report_path.name,
                "mime_type": "application/pdf",
                "metadata": {"report_type": "research_run_record"},
            }
        )
        validate_result(
            result,
            output_dir=output_dir,
            require_artifacts_exist=True,
        )
        return str(report_path)
    except Exception:
        LOGGER.exception(
            "Failed to generate task report",
            extra={
                "request_id": result.get("request_id", "unknown"),
                "module_id": result.get("module_id", "unknown"),
            },
        )
        result["warnings"].append("科研任务 PDF 运行记录生成失败。")
        return None


def _stage_uploaded_files(
    uploaded_files: list[str],
    input_dir: str | Path,
) -> None:
    """Copy uploaded files into this request's isolated input directory."""

    destination = Path(input_dir).resolve()
    seen_names: set[str] = set()
    for uploaded in uploaded_files:
        source_value = getattr(uploaded, "name", uploaded)
        source = Path(str(source_value)).resolve(strict=True)
        if not source.is_file():
            raise ValueError(f"不是普通文件：{source.name}")
        filename = source.name
        normalized_name = filename.casefold()
        if filename in {"", ".", ".."} or normalized_name in seen_names:
            raise ValueError(f"文件名为空或重复：{filename}")
        seen_names.add(normalized_name)
        target = (destination / filename).resolve()
        try:
            target.relative_to(destination)
        except ValueError as exc:
            raise ValueError("文件名包含非法路径") from exc
        shutil.copy2(source, target)


def build_app() -> gr.Blocks:
    registry = create_default_registry()
    catalog = registry.catalog()
    online_ready = registry.online_ready()
    online_choices = [
        (module.display_name, module.module_id)
        for module in catalog
        if module.online
    ]

    rows = [
        [
            module.module_id,
            module.display_name,
            module.task_type,
            STATUS_LABELS.get(module.status, module.status),
            "在线推理" if module.online else "离线实验",
            module.owner_role,
            module.summary,
        ]
        for module in catalog
    ]

    with gr.Blocks(title="肺癌多模态平台", analytics_enabled=False) as app:
        gr.Markdown("# 肺癌多模态分析平台")
        if online_ready:
            gr.Markdown(f"在线模块就绪：{len(online_ready)} 个")
        else:
            gr.Markdown(
                "当前没有通过验收的在线模块。提交任务只会返回明确的未就绪状态，不会生成模拟预测。"
            )
        gr.Markdown(
            "本平台用于科研演示和模块集成验证，不替代临床诊断、筛查或治疗决策。"
        )

        with gr.Tabs():
            with gr.Tab("模块状态"):
                gr.Dataframe(
                    value=rows,
                    headers=[
                        "模块 ID",
                        "模块",
                        "任务类型",
                        "状态",
                        "形态",
                        "负责人",
                        "当前说明",
                    ],
                    datatype=["str"] * 7,
                    interactive=False,
                    wrap=True,
                )
            with gr.Tab("推理任务"):
                gr.Markdown(
                    "这里是统一调度测试入口。模块负责人接入适配器后，沿用同一请求和结果结构。"
                )
                module_input = gr.Dropdown(
                    choices=online_choices,
                    label="在线模块",
                    value=online_choices[0][1] if online_choices else None,
                    interactive=bool(online_choices),
                )
                file_input = gr.File(
                    label="输入文件",
                    file_count="multiple",
                    type="filepath",
                )
                payload_input = gr.Code(
                    value=json.dumps(
                        {
                            "inputs": {
                                "image": {
                                    "path": "input/example.nii.gz",
                                    "kind": "medical_image",
                                }
                            },
                            "options": {},
                            "trace": {"dataset_id": "public-demo"},
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    language="json",
                    label="请求内容",
                    interactive=True,
                )
                submit = gr.Button("提交任务", variant="primary", interactive=True)
                task_status = gr.Markdown("尚未提交任务。")
                result_output = gr.JSON(label="统一结果")
                report_output = gr.File(label="科研任务运行记录 PDF")
                submit.click(
                    fn=lambda module_id, payload, uploaded_files: run_task_with_report(
                        module_id, payload, registry, uploaded_files
                    ),
                    inputs=[module_input, payload_input, file_input],
                    outputs=[task_status, result_output, report_output],
                )

    return app


def _status_text(result: dict[str, Any]) -> str:
    status = result.get("status", "unknown")
    request_id = result.get("request_id", "unknown")
    error = result.get("error")
    if error:
        return (
            f"任务 `{request_id}`：`{status}`，"
            f"`{error.get('code', 'UNKNOWN')}`：{error.get('message', '')}"
        )
    return f"任务 `{request_id}`：`{status}`"


if __name__ == "__main__":
    build_app().launch(server_name="127.0.0.1", server_port=7860)
