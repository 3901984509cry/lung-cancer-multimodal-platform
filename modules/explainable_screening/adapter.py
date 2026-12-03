"""Platform entry points for EEE RNA-seq screening."""

from common.contracts import SCHEMA_VERSION
from modules._lung_module_inputs import blocked_result


def get_manifest() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "module_id": "explainable_screening",
        "display_name": "可解释早筛",
        "status": "blocked",
        "task_type": "classification",
        "description": "使用 RNA-seq 特征进行科研分类，并展示单样本模型解释。",
        "inputs": [
            {
                "name": "gene_expression",
                "kind": "feature_table",
                "required": True,
                "modality": "RNA-seq",
                "accepted_formats": [".csv"],
                "constraints": "CSV 用于联调，正式列名、单位、顺序和缺失值规则待训练资产核对。",
            }
        ],
        "outputs": ["classification", "feature_attribution"],
        "model": {"name": "EEE", "version": "unknown", "weights_sha256": "unknown"},
        "preprocess_version": "unknown",
        "device_requirements": "unknown",
        "limitations": ["待核对已拟合模型、预处理及获准使用的基准样例。"],
    }


def load_model(config: dict) -> None:
    """There is no verified model to initialize in the blocked adapter."""


def run(request: dict, context: dict) -> dict:
    return blocked_result(
        request,
        context,
        get_manifest(),
        "待提供获准使用的 EEE 已拟合模型、预处理规则与可复跑的基准样例。",
    )
