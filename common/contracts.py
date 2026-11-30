"""JSON-safe request and result helpers shared by platform modules."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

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

    return {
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
            "started_at": datetime.now(timezone.utc).isoformat(),
            "duration_ms": 0,
        },
        "warnings": [],
        "error": {
            "code": code,
            "message": message,
            "retryable": retryable,
        },
    }


def validate_result(result: dict[str, Any]) -> None:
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
    if not isinstance(result["artifacts"], list):
        raise ValueError("artifacts must be a list")
    if not isinstance(result["provenance"], dict):
        raise ValueError("provenance must be an object")
    if not isinstance(result["warnings"], list):
        raise ValueError("warnings must be a list")
    if result["status"] == "ok" and result["error"] is not None:
        raise ValueError("Successful results must have error=null")
    if result["status"] in ERROR_STATUSES and not isinstance(result["error"], dict):
        raise ValueError("Error results must include an error object")
    if result["status"] in ERROR_STATUSES:
        error_fields = {"code", "message", "retryable"}
        if error_fields - result["error"].keys():
            raise ValueError("Error object is missing required fields")

    try:
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Result must be JSON serializable without NaN/Infinity") from exc
