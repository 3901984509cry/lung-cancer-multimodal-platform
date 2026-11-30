"""Runtime helpers owned by the platform integration layer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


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
    root = Path(base_dir).resolve() / safe_id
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
