"""Shared JSON contracts for platform requests, results, and artifacts."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

SCHEMA_VERSION = "1.0"
RESULT_STATUSES = {
    "ok",
    "module_not_ready",
    "invalid_input",
    "missing_asset",
    "inference_error",
    "timeout",
}
ERROR_STATUSES = RESULT_STATUSES - {"ok"}
PROVENANCE_FIELDS = {
    "input_source",
    "input_sample_id",
    "preprocess_version",
    "code_commit",
    "model_name",
    "model_version",
    "weights_sha256",
    "device",
    "started_at",
    "duration_ms",
}
EXPLANATION_FIELDS = {
    "kind",
    "method",
    "summary",
    "evidence_level",
    "supports_causal_claim",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_request(
    module_id: str,
    inputs: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
    trace: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Create the request envelope consumed by every module adapter."""

    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id or f"req-{uuid4()}",
        "module_id": module_id,
        "inputs": inputs or {},
        "options": options or {},
        "trace": trace or {},
    }


def create_success_result(
    request_id: str,
    module_id: str,
    prediction: dict[str, Any] | None = None,
    artifacts: list[dict[str, Any]] | None = None,
    explanation: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    """Create a result envelope that adapters can fill with model output."""

    result = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "module_id": module_id,
        "status": "ok",
        "prediction": prediction,
        "artifacts": artifacts or [],
        "explanation": {
            "kind": "none",
            "method": None,
            "summary": None,
            "evidence_level": "model_output",
            "supports_causal_claim": False,
            **(explanation or {}),
        },
        "provenance": {
            "input_source": "unknown",
            "input_sample_id": "unknown",
            "preprocess_version": "unknown",
            "code_commit": "unknown",
            "model_name": "unknown",
            "model_version": "unknown",
            "weights_sha256": "unknown",
            "device": "unknown",
            "started_at": utc_now(),
            "duration_ms": 0,
            **(provenance or {}),
        },
        "warnings": warnings or [],
        "error": None,
    }
    validate_result(result)
    return result


def create_error_result(
    request_id: str,
    module_id: str,
    status: str,
    code: str,
    message: str,
    retryable: bool = False,
) -> dict[str, Any]:
    if status not in ERROR_STATUSES:
        raise ValueError(f"Unsupported error status: {status}")

    result = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "module_id": module_id,
        "status": status,
        "prediction": None,
        "artifacts": [],
        "explanation": {
            "kind": "none",
            "method": None,
            "summary": None,
            "evidence_level": "model_output",
            "supports_causal_claim": False,
        },
        "provenance": {
            "input_source": "unknown",
            "input_sample_id": "unknown",
            "preprocess_version": "unknown",
            "code_commit": "unknown",
            "model_name": "unknown",
            "model_version": "unknown",
            "weights_sha256": "unknown",
            "device": "unknown",
            "started_at": utc_now(),
            "duration_ms": 0,
        },
        "warnings": [],
        "error": {
            "code": code,
            "message": message,
            "retryable": retryable,
        },
    }
    validate_result(result)
    return result


def validate_request(
    request: Any,
    workspace_dir: str | os.PathLike[str] | None = None,
) -> str | None:
    """Return a user-facing validation error, or ``None`` for a valid request."""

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

    for input_name, input_spec in request["inputs"].items():
        if not isinstance(input_name, str) or not input_name:
            return "inputs 的字段名必须是非空字符串。"
        if not isinstance(input_spec, dict) or "path" not in input_spec:
            continue
        path = input_spec["path"]
        if not isinstance(path, str) or not path:
            return f"输入 {input_name} 的 path 必须是非空字符串。"
        if _is_absolute_or_traversal(path):
            return f"输入 {input_name} 的 path 必须是任务工作区内的相对路径。"
        if workspace_dir is not None and not _is_within_directory(
            Path(workspace_dir), Path(path)
        ):
            return f"输入 {input_name} 的 path 超出任务工作区。"
    return None


def validate_result(
    result: Any,
    output_dir: str | os.PathLike[str] | None = None,
    require_artifacts_exist: bool = False,
) -> None:
    """Validate the shared result envelope and, optionally, artifact locations."""

    if not isinstance(result, dict):
        raise ValueError("Result must be a JSON object")

    required = {
        "schema_version",
        "request_id",
        "module_id",
        "status",
        "prediction",
        "artifacts",
        "explanation",
        "provenance",
        "warnings",
        "error",
    }
    missing = required - result.keys()
    if missing:
        raise ValueError(f"Missing result fields: {', '.join(sorted(missing))}")
    if result["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported result schema_version")
    if result["status"] not in RESULT_STATUSES:
        raise ValueError(f"Unsupported result status: {result['status']}")
    if not isinstance(result["request_id"], str) or not result["request_id"]:
        raise ValueError("request_id must be a non-empty string")
    if not isinstance(result["module_id"], str) or not result["module_id"]:
        raise ValueError("module_id must be a non-empty string")
    if result["prediction"] is not None and not isinstance(result["prediction"], dict):
        raise ValueError("prediction must be an object or null")
    if not isinstance(result["explanation"], dict):
        raise ValueError("explanation must be an object")
    if EXPLANATION_FIELDS - result["explanation"].keys():
        raise ValueError("explanation is missing required fields")
    if not isinstance(result["explanation"]["supports_causal_claim"], bool):
        raise ValueError("supports_causal_claim must be boolean")
    if (
        result["explanation"]["supports_causal_claim"]
        and result["explanation"]["evidence_level"] != "causal_estimate"
    ):
        raise ValueError(
            "supports_causal_claim=true requires evidence_level=causal_estimate"
        )
    if not isinstance(result["artifacts"], list):
        raise ValueError("artifacts must be a list")
    for artifact in result["artifacts"]:
        _validate_artifact(artifact, output_dir, require_artifacts_exist)
    if not isinstance(result["provenance"], dict):
        raise ValueError("provenance must be an object")
    if PROVENANCE_FIELDS - result["provenance"].keys():
        raise ValueError("provenance is missing required fields")
    if not isinstance(result["warnings"], list) or not all(
        isinstance(item, str) for item in result["warnings"]
    ):
        raise ValueError("warnings must be a list of strings")
    if result["status"] == "ok" and result["error"] is not None:
        raise ValueError("Successful results must have error=null")
    if result["status"] in ERROR_STATUSES and not isinstance(result["error"], dict):
        raise ValueError("Error results must include an error object")
    if result["status"] in ERROR_STATUSES:
        error_fields = {"code", "message", "retryable"}
        if error_fields - result["error"].keys():
            raise ValueError("Error object is missing required fields")
        if not isinstance(result["error"]["retryable"], bool):
            raise ValueError("error.retryable must be boolean")

    try:
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Result must be JSON serializable without NaN/Infinity") from exc


def _validate_artifact(
    artifact: Any,
    output_dir: str | os.PathLike[str] | None,
    require_exists: bool,
) -> None:
    if not isinstance(artifact, dict):
        raise ValueError("Each artifact must be an object")
    required = {"kind", "path", "mime_type", "metadata"}
    if required - artifact.keys():
        raise ValueError("Artifact is missing required fields")
    if not isinstance(artifact["path"], str) or not artifact["path"]:
        raise ValueError("Artifact path must be a non-empty string")
    if _is_absolute_or_traversal(artifact["path"]):
        raise ValueError("Artifact path must be relative and cannot contain '..'")
    if not isinstance(artifact["metadata"], dict):
        raise ValueError("Artifact metadata must be an object")
    if output_dir is not None:
        root = Path(output_dir).resolve()
        candidate = (root / artifact["path"]).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError("Artifact path escapes output_dir") from exc
        if require_exists and not candidate.is_file():
            raise ValueError(f"Artifact does not exist: {artifact['path']}")


def _is_absolute_or_traversal(path: str) -> bool:
    normalized = path.replace("\\", "/")
    if os.path.isabs(path) or Path(path).is_absolute():
        return True
    if len(normalized) >= 2 and normalized[1] == ":":
        return True
    return any(part == ".." for part in normalized.split("/"))


def _is_within_directory(root: Path, relative_path: Path) -> bool:
    root_resolved = root.resolve()
    candidate = (root_resolved / relative_path).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError:
        return False
    return True
