"""Request checks for the lung cancer research adapters."""

from pathlib import PureWindowsPath
from time import perf_counter

from common.contracts import SCHEMA_VERSION, create_error_result
from common.runtime import resolve_workspace_path


def blocked_result(request, context, manifest, asset_message, paired_inputs=False):
    started = perf_counter()
    malformed = not isinstance(request, dict)
    if malformed:
        request = {}

    request_id = request.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        request_id = "unknown"
        malformed = True

    module_id = manifest["module_id"]
    status = "invalid_input"
    inputs = request.get("inputs")
    trace = request.get("trace", {})
    if (
        malformed
        or request.get("schema_version") != SCHEMA_VERSION
        or request.get("module_id") != module_id
        or not isinstance(inputs, dict)
        or not isinstance(trace, dict)
    ):
        code, message = "INVALID_REQUEST", "请检查请求版本、模块标识和输入结构。"
    elif request.get("options", {}) != {}:
        code, message = "UNSUPPORTED_OPTIONS", "当前版本仅接受空的 options 对象。"
    else:
        error = _check_inputs(inputs, context.get("workspace_dir"), manifest["inputs"])
        if error is None and paired_inputs:
            error = _check_pair(inputs, manifest["inputs"])
        if error is None:
            status = "missing_asset"
            code, message = "MODEL_ASSETS_UNVERIFIED", asset_message
        else:
            code, message = error

    result = create_error_result(request_id, module_id, status, code, message)
    result["provenance"].update(
        model_name=manifest["model"]["name"],
        model_version=manifest["model"]["version"],
        weights_sha256=manifest["model"]["weights_sha256"],
        preprocess_version=manifest["preprocess_version"],
        duration_ms=round((perf_counter() - started) * 1000),
    )
    trace = trace if isinstance(trace, dict) else {}
    for key, value in {
        "input_source": trace.get("dataset_id"),
        "input_sample_id": trace.get("sample_id"),
        "code_commit": context.get("code_commit"),
        "device": context.get("device"),
    }.items():
        if isinstance(value, str) and value:
            result["provenance"][key] = value
    return result


def _check_inputs(inputs, workspace_dir, fields):
    for field in fields:
        name = field["name"]
        if name not in inputs:
            return "MISSING_REQUIRED_INPUT", f"缺少必需输入 {name}。"
        entry = inputs[name]
        if not isinstance(entry, dict) or entry.get("modality") != field["modality"]:
            return "INVALID_INPUT_MODALITY", f"请检查 {name} 的输入结构和模态。"
        file_format = entry.get("format")
        relative_path = entry.get("path")
        if not isinstance(relative_path, str) or not relative_path:
            return "INVALID_INPUT_PATH", f"请为 {name} 提供任务工作区内的相对路径。"
        if (
            not isinstance(file_format, str)
            or file_format.lower() not in field["accepted_formats"]
            or not relative_path.lower().endswith(file_format.lower())
        ):
            formats = "、".join(field["accepted_formats"])
            return "UNSUPPORTED_INPUT_FORMAT", f"{name} 的联调格式为 {formats}。"
        if not _is_task_file(relative_path, workspace_dir):
            return "INVALID_INPUT_PATH", f"请检查 {name} 文件是否位于当前任务工作区内。"
    return None


def _is_task_file(relative_path, workspace_dir):
    windows_path = PureWindowsPath(relative_path)
    if windows_path.anchor or any(part == ".." or ":" in part for part in windows_path.parts):
        return False
    try:
        resolve_workspace_path(workspace_dir, windows_path.as_posix(), require_exists=True)
    except (OSError, TypeError, ValueError, RuntimeError):
        return False
    return True


def _check_pair(inputs, fields):
    pair_ids = []
    for field in fields:
        name = field["name"]
        metadata = inputs[name].get("metadata")
        pair_id = metadata.get("pair_id") if isinstance(metadata, dict) else None
        if not isinstance(pair_id, str) or not pair_id.strip():
            return "MISSING_PAIR_ID", f"请为 {name} 提供去标识化的病例配对编号。"
        pair_ids.append(pair_id)
    if len(set(pair_ids)) != 1:
        return "CASE_PAIR_MISMATCH", "病理和基因组输入需要来自同一病例。"
    return None
