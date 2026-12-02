"""Platform entry points for MFF-FA survival prediction."""

from common.contracts import SCHEMA_VERSION
from modules._lung_module_inputs import blocked_result


def get_manifest() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "module_id": "multimodal_prognosis",
        "display_name": "多模态预后",
        "status": "blocked",
        "task_type": "survival_prediction",
        "description": "融合配对的病理和基因组特征，输出科研用生存风险分数。",
        "inputs": [
            {
                "name": "pathology_features",
                "kind": "feature_matrix",
                "required": True,
                "modality": "WSI",
                "accepted_formats": [".npy"],
                "constraints": "联调用预提取特征容器，模型维度和顺序待核对。metadata 包含 pair_id。",
            },
            {
                "name": "genomics_features",
                "kind": "feature_table",
                "required": True,
                "modality": "genomics",
                "accepted_formats": [".csv"],
                "constraints": "CSV 用于联调，正式列定义和分组待核对。metadata 包含同一病例的 pair_id。",
            },
        ],
        "outputs": ["survival_risk_score"],
        "model": {"name": "MFF-FA", "version": "unknown", "weights_sha256": "unknown"},
        "preprocess_version": "unknown",
        "device_requirements": "unknown",
        "limitations": ["待核对推理代码、模型权重、配对样例和生存终点。"],
    }


def load_model(config: dict) -> None:
    """There is no verified model to initialize in the blocked adapter."""


def run(request: dict, context: dict) -> dict:
    return blocked_result(
        request,
        context,
        get_manifest(),
        "待提供获准使用的 MFF-FA 推理代码、权重、训练时的特征规则与配对基准样例。",
        paired_inputs=True,
    )
