"""Runtime helpers owned by the platform integration layer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from uuid import uuid4


def resolve_workspace_path(
    workspace_dir: str | Path,
    relative_path: str,
    *,
    require_exists: bool = False,
) -> Path:
    """Resolve a task-relative path and reject traversal or symlink escapes."""

    normalized = relative_path.replace("\\", "/")
    if (
        not normalized
        or Path(relative_path).is_absolute()
        or (len(normalized) >= 2 and normalized[1] == ":")
        or any(part == ".." for part in normalized.split("/"))
    ):
        raise ValueError("任务路径必须是工作区内的相对路径。")
    root = Path(workspace_dir).resolve()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("任务路径超出工作区。") from exc
    if require_exists and not candidate.is_file():
        raise FileNotFoundError(f"任务输入文件不存在：{relative_path}")
    return candidate


def create_task_context(
    base_dir: str | Path,
    request_id: Any,
    *,
    device: str = "cpu",
    logger: Any = None,
) -> dict[str, Any]:
    """Create an isolated task workspace for one request."""

    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(request_id)).strip(".-")
    safe_id = safe_id[:80] or "request"
    root = Path(base_dir).resolve() / f"{safe_id}-{uuid4().hex[:8]}"
    input_dir = root / "input"
    output_dir = root / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return {
        "workspace_dir": root,
        "input_dir": input_dir,
        "output_dir": output_dir,
        "device": device,
        "logger": logger,
    }
