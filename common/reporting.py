"""PDF export for auditable research task run records."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT_NAME = "PlatformCJK"
_FONT_REGISTERED = False


def write_task_report(result: dict[str, Any], output_path: str | Path) -> Path:
    """Write a Chinese-capable PDF run record with an embedded font when available."""

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _register_cjk_font()
    page_width, page_height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4, pageCompression=1)
    lines = _report_lines(result)
    y = page_height - 42
    for index, line in enumerate(lines):
        if y < 42:
            pdf.showPage()
            y = page_height - 42
        pdf.setFont(FONT_NAME, 15 if index == 0 else 9)
        pdf.drawString(42, y, line)
        y -= 16 if index == 0 else 13
    pdf.save()
    return path


def _register_cjk_font() -> None:
    global _FONT_REGISTERED, FONT_NAME
    if _FONT_REGISTERED:
        return

    candidates = []
    configured_font = os.environ.get("PLATFORM_CJK_FONT")
    if configured_font:
        candidates.append(Path(configured_font))
    candidates.extend(
        [
            Path("C:/Windows/Fonts/msyh.ttc"),
            Path("C:/Windows/Fonts/simhei.ttf"),
            Path("C:/Windows/Fonts/simsun.ttc"),
            Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/System/Library/Fonts/PingFang.ttc"),
        ]
    )
    for font_path in candidates:
        if not font_path.is_file():
            continue
        try:
            pdfmetrics.registerFont(
                TTFont(FONT_NAME, str(font_path), subfontIndex=0)
            )
            _FONT_REGISTERED = True
            return
        except Exception:
            continue

    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    FONT_NAME = "STSong-Light"
    _FONT_REGISTERED = True


def _report_lines(result: dict[str, Any]) -> list[str]:
    provenance = result.get("provenance") or {}
    error = result.get("error")
    prediction = result.get("prediction")
    content = [
        "肺癌多模态平台 - 科研任务运行记录",
        "非临床报告：不构成诊断、筛查或治疗建议，也不证明生物学因果关系。",
        "",
        f"任务编号：{result.get('request_id', 'unknown')}",
        f"模块 ID：{result.get('module_id', 'unknown')}",
        f"任务状态：{result.get('status', 'unknown')}",
        f"输入来源：{provenance.get('input_source', 'unknown')}",
        f"样本标识：{provenance.get('input_sample_id', 'unknown')}",
        f"预处理版本：{provenance.get('preprocess_version', 'unknown')}",
        f"代码版本：{provenance.get('code_commit', 'unknown')}",
        f"模型名称/版本：{provenance.get('model_name', 'unknown')} / "
        f"{provenance.get('model_version', 'unknown')}",
        f"权重 SHA-256：{provenance.get('weights_sha256', 'unknown')}",
        f"运行设备：{provenance.get('device', 'unknown')}",
        f"开始时间：{provenance.get('started_at', 'unknown')}",
        f"运行耗时（毫秒）：{provenance.get('duration_ms', 'unknown')}",
        "",
        "预测结果",
    ]
    if prediction is None:
        content.append("无：任务没有产生预测结果。")
    else:
        content.extend(_flatten_value(prediction, "结果"))
    content.extend(["", "解释信息"])
    content.extend(_flatten_value(result.get("explanation") or {}, "解释"))
    if error:
        content.extend(
            [
                "",
                "任务错误",
                f"错误代码：{error.get('code', 'unknown')}",
                f"说明：{error.get('message', 'unknown')}",
            ]
        )
    warnings = result.get("warnings") or []
    if warnings:
        content.extend(["", "警告", *[f"- {item}" for item in warnings]])
    artifacts = result.get("artifacts") or []
    if artifacts:
        content.extend(["", "结果文件"])
        content.extend(
            f"- {item.get('kind', 'artifact')}: {item.get('path', 'unknown')}"
            for item in artifacts
        )

    wrapped: list[str] = []
    for line in content:
        wrapped.extend(line[index : index + 48] for index in range(0, len(line), 48))
        if not line:
            wrapped.append("")
    return wrapped


def _flatten_value(value: Any, prefix: str) -> list[str]:
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            lines.extend(_flatten_value(item, f"{prefix}.{key}"))
        return lines or [f"{prefix}：无"]
    if isinstance(value, list):
        lines = []
        for index, item in enumerate(value):
            lines.extend(_flatten_value(item, f"{prefix}[{index}]"))
        return lines or [f"{prefix}：无"]
    if value is None:
        rendered = "无"
    elif isinstance(value, bool):
        rendered = "是" if value else "否"
    else:
        rendered = str(value)
    return [f"{prefix}：{rendered}"]
