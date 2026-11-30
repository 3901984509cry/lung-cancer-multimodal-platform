"""Central catalog of planned platform modules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModuleDefinition:
    module_id: str
    display_name: str
    task_type: str
    status: str
    online: bool
    owner_role: str
    summary: str


MODULE_DEFINITIONS = (
    ModuleDefinition(
        module_id="virtual_staining",
        display_name="虚拟染色",
        task_type="image_translation",
        status="planned",
        online=True,
        owner_role="模块负责人 A",
        summary="等待代码、权重、预处理和样例核验。",
    ),
    ModuleDefinition(
        module_id="petct_segmentation",
        display_name="PET-CT 分割",
        task_type="segmentation",
        status="planned",
        online=True,
        owner_role="模块负责人 B",
        summary="等待 CT/PET 配对规则、模型资产和几何信息核验。",
    ),
    ModuleDefinition(
        module_id="explainable_screening",
        display_name="可解释早筛",
        task_type="classification",
        status="planned",
        online=True,
        owner_role="模块负责人 C",
        summary="等待特征定义、模型资产和解释方法核验。",
    ),
    ModuleDefinition(
        module_id="multimodal_prognosis",
        display_name="多模态预后",
        task_type="survival_prediction",
        status="planned",
        online=True,
        owner_role="模块负责人 C（第二优先级）",
        summary="等待终点、时间窗、删失规则与多模态配对资产核验。",
    ),
    ModuleDefinition(
        module_id="longtail_robustness",
        display_name="长尾鲁棒性",
        task_type="offline_evaluation",
        status="planned",
        online=False,
        owner_role="训练/评估负责人",
        summary="离线训练与评估方向，不作为单病例在线推理模块。",
    ),
)
