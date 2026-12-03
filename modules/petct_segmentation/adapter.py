"""Unified platform adapter for a locally trained PET/CT model."""
from __future__ import annotations

import hashlib
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np

from common.contracts import create_error_result, create_success_result, validate_request

MODULE_ID = "petct_segmentation"
PREPROCESS_VERSION = "petct-paper-inspired-2p5d-v1"
_runtime: dict[str, Any] | None = None
_load_error = "未配置已训练权重。"


def get_manifest() -> dict[str, Any]:
    ready = _runtime is not None
    return {
        "schema_version": "1.0", "module_id": MODULE_ID, "display_name": "PET-CT 肿瘤分割",
        "status": "experimental" if ready else "blocked", "task_type": "segmentation",
        "description": "论文启发的 2.5D PET/CT 融合分割复现；当前实现不是作者原始 Swin 网络。",
        "inputs": [
            {"name": "pet", "kind": "medical_image", "required": True, "modality": "PET", "accepted_formats": [".npy"], "constraints": "已 SUV 校准并与 CT 同网格的 3D NumPy 数组；轴顺序必须与 sidecar 元数据一致。"},
            {"name": "ct", "kind": "medical_image", "required": True, "modality": "CT", "accepted_formats": [".npy"], "constraints": "已转 HU、方向/spacing/origin/direction 与 PET 完全一致的 3D NumPy 数组。"},
            {"name": "geometry", "kind": "json", "required": True, "modality": "metadata", "accepted_formats": [".json"], "constraints": "必须包含 same_study_id、orientation、spacing_mm、origin_mm、direction；调用方保证已物理配准。"},
        ],
        "outputs": ["segmentation_mask"],
        "model": {"name": "PETCTFusionNet", "version": _runtime["version"] if ready else "untrained", "weights_sha256": _runtime["sha256"] if ready else "unknown"},
        "preprocess_version": PREPROCESS_VERSION, "device_requirements": "cpu_or_gpu",
        "limitations": ["团队按论文思路新实现的轻量残差 2D encoder-decoder，不是论文所称 Swin Transformer 原样实现。", "没有经验证的数据或 checkpoint 时保持 blocked，不产出分割。", "输入要求调用前完成 DICOM/NIfTI 转换、SUV/HU 校准、配准和同网格检查；本适配器不隐式重采样。", "标签阈值参数为团队可配置假设，需用作者协议/代码确认。", "科研复现候选，不用于诊断或治疗决策。"],
    }


def load_model(config: dict[str, Any]) -> None:
    global _runtime, _load_error
    _runtime = None
    checkpoint = config.get("checkpoint") if isinstance(config, dict) else None
    if not checkpoint or not Path(checkpoint).is_file():
        _load_error = "checkpoint 配置缺失或文件不存在。"
        return
    import torch
    from modules.petct_segmentation.model import PETCTFusionNet
    device = str(config.get("device", "cpu"))
    payload = torch.load(checkpoint, map_location=device, weights_only=True)
    model = PETCTFusionNet(payload.get("fusion", "hyper"), tuple(payload.get("widths", (24, 48, 96, 192))))
    model.load_state_dict(payload["model_state"])
    model.to(device).eval()
    digest = hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()
    _runtime = {"torch": torch, "model": model, "device": device, "sha256": digest,
                "version": str(config.get("model_version", "team-repro-v1")), "checkpoint": str(checkpoint)}
    _load_error = ""


def _safe_input(root: Path, spec: dict[str, Any]) -> Path:
    rel = Path(spec.get("path", ""))
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("输入路径必须是任务工作区内的相对路径。")
    path = (root / rel).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("输入文件不存在或越出任务工作区。")
    return path


def run(request: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    request_id = request.get("request_id", "unknown") if isinstance(request, dict) else "unknown"
    if _runtime is None:
        return create_error_result(request_id, MODULE_ID, "module_not_ready", "MODEL_NOT_READY", _load_error or "模型尚未加载。")
    root = Path(context["workspace_dir"]).resolve()
    output = Path(context["output_dir"]).resolve()
    started, tick = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    err = validate_request(request, root)
    if err:
        return create_error_result(request_id, MODULE_ID, "invalid_input", "INVALID_REQUEST", err)
    try:
        inputs = request["inputs"]
        if not all(k in inputs for k in ("pet", "ct", "geometry")):
            raise ValueError("必须提供 PET、CT 和 geometry 输入。")
        pet_path, ct_path = _safe_input(root, inputs["pet"]), _safe_input(root, inputs["ct"])
        geom_path = _safe_input(root, inputs["geometry"])
        import json
        meta = json.loads(geom_path.read_text(encoding="utf-8"))
        if not meta.get("same_study_id"):
            raise ValueError("缺少 CT/PET 同一检查配对标识。")
        pet, ct = np.load(pet_path, allow_pickle=False), np.load(ct_path, allow_pickle=False)
        if pet.ndim != 3 or ct.ndim != 3 or pet.shape != ct.shape:
            raise ValueError("PET 与 CT 必须是 shape 相同的 3D 数组。")
        from modules.petct_segmentation.geometry import VolumeGeometry, compare_geometries
        def as_geo(m):
            return VolumeGeometry(tuple(m["shape"]), tuple(m["spacing_mm"]), tuple(m["origin_mm"]), tuple(tuple(r) for r in m["direction"]), m["orientation"])
        if tuple(meta.get("shape", ())) != tuple(pet.shape):
            raise ValueError("geometry 元数据 shape 与影像数组不一致。")
        if compare_geometries(as_geo(meta["ct"]), as_geo(meta["pet"])):
            raise ValueError("CT/PET 物理几何不一致；请先核验配准和重采样。")
        if tuple(meta["ct"]["shape"]) != tuple(ct.shape):
            raise ValueError("CT 几何 shape 与影像数组不一致。")
        from modules.petct_segmentation.preprocessing import ct_window_hu, normalize_pet_suv
        pet_n = normalize_pet_suv(pet, meta.get("pet_suv_upper"))
        ct_n = ct_window_hu(ct, meta.get("ct_window_width", 1500), meta.get("ct_window_level", -550))
        # Paper groups 32 adjacent slices. Run centered 2.5D context per slice;
        # boundary slices are zero-padded in the context axis.
        torch, model, device = _runtime["torch"], _runtime["model"], _runtime["device"]
        volume_out = np.zeros(pet.shape, dtype=np.uint8)
        for z in range(pet.shape[0]):
            indices = np.clip(np.arange(z - 15, z + 17), 0, pet.shape[0] - 1)
            x = np.stack((pet_n[indices].mean(axis=0), ct_n[indices].mean(axis=0)), axis=0)[None]
            with torch.inference_mode():
                logits = model(torch.from_numpy(x.astype(np.float32)).to(device))
            # 2D prediction per target slice, threshold is explicit configuration.
            volume_out[z] = (torch.sigmoid(logits)[0, 0].cpu().numpy() >= float(request.get("options", {}).get("threshold", 0.5))).astype(np.uint8)
        if volume_out.shape != ct.shape:
            raise ValueError("内部错误：预测 mask 未保持 CT 体素尺寸。")
        output.mkdir(parents=True, exist_ok=True)
        dest = output / f"petct_mask_{uuid4().hex}.npy"
        with dest.open("xb") as stream:
            np.save(stream, volume_out, allow_pickle=False)
        trace = request.get("trace", {})
        result = create_success_result(request_id, MODULE_ID,
            prediction={"task_type": "segmentation", "label": None, "score": None, "score_name": None, "endpoint": "binary_tumor_mask", "horizon_days": None},
            artifacts=[{"kind": "segmentation_mask", "path": dest.relative_to(root).as_posix(), "mime_type": "application/octet-stream", "metadata": {"format": "npy", "shape": list(volume_out.shape), "label_map": {"0": "background", "1": "tumor"}, "reference_geometry": meta["ct"], "threshold": float(request.get("options", {}).get("threshold", 0.5))}}],
            provenance={"input_source": trace.get("dataset_id", "unknown"), "input_sample_id": trace.get("sample_id", "unknown"), "preprocess_version": PREPROCESS_VERSION, "code_commit": "unknown", "model_name": "PETCTFusionNet", "model_version": _runtime["version"], "weights_sha256": _runtime["sha256"], "device": device, "started_at": started})
        result["provenance"]["duration_ms"] = round((time.perf_counter() - tick) * 1000, 3)
        result["warnings"] = ["团队复现模型，尚未以论文作者权重/测试集验证；mask 保存体素与 shape 对齐，写回物理几何需由平台使用 metadata sidecar。"]
        return result
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return create_error_result(request_id, MODULE_ID, "invalid_input", "PETCT_INPUT_INVALID", str(exc))
    except Exception:
        (context.get("logger") or logging.getLogger(__name__)).exception("PET-CT inference failed request_id=%s", request_id)
        return create_error_result(request_id, MODULE_ID, "inference_error", "INFERENCE_FAILED", "分割运行失败，请凭 request_id 查看受控日志。")
