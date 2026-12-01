# 虚拟染色模块（STNHCL）

截至 2026-12-01：**blocked**。已完成论文/官方源码核查、最小生成器提取、契约适配层及无权重测试；未取得匹配 checkpoint，尚未运行真实染色推理。加载真实权重后也只标记 experimental，团队验收通过后才讨论 ready。

本模块对应 `docs/接口契约.md` v1.0，只修改 `modules/virtual_staining/`。公共接口、UI、主依赖保持由集成人员维护。详细证据见 [资产核查](ASSET_AUDIT.md)，接手信息见 [交接单](handoff_virtual_staining.md)。

## 来源和实现范围

- 论文：STNHCL，ICME 2025，DOI `10.1109/ICME59968.2025.11208933`；[作者论文页](https://arxiv.org/abs/2503.09523)。
- [官方代码](https://github.com/Whywwwzzzg/STNHCL/tree/ae5e6af89c9930f888388310827f38ea0892412e)，固定 commit `ae5e6af89c9930f888388310827f38ea0892412e`，Apache-2.0。
- `vendor/generator.py` 取自官方 **network_GramGAN_test.py** 的生成器和所需层，以及 `utils.py` 的 `gram_matrix`。保留所选类/函数体；移除了无关损失、判别器、导入和打印设置。许可证随附，修改说明在文件头，来源记录在 `vendor/UPSTREAM.json`。
- 原始训练入口不是可直接运行的平台接口：它会读取固定训练路径、初始化判别器/训练损失；推理适配器只加载生成器，不需要 DGL、OpenCV、TensorBoard 或 torchvision。
- 本次不是重新训练或完整复现论文。超图对比学习和双正态负样本加权属于训练目标，本次未改写这些目标，也未声称复现其训练效果。

## 首版输入、预处理与输出

| 项目 | 当前策略及依据 |
|---|---|
| 输入字段 | `inputs.image.path`：任务工作区内相对路径；不依赖原始文件名中的标签 |
| 图像 | PNG/JPEG/单页 TIFF；256×256、8 位 RGB；拒绝灰度、透明通道、多帧和异常 EXIF 方向 |
| 元数据 | `inputs.image.metadata.source_stain`、`tissue` 必填，必须与加载资产记录一致 |
| 选项 | `options.target_stain` 必填；只能选择资产记录中的目标，不能与来源染色相同 |
| 归一化 | RGB → float32 `/255` → `(x-0.5)/0.5` → 连续 `[1,3,256,256]`，保持 torchvision 原算术顺序 |
| 推理 | 固定 ngf=64、实际 8 个残差块；batch=1；四维目标 one-hot；eval + inference_mode；串行保护上游可变中间属性 |
| 输出 | 相同 256×256、RGB uint8 PNG，反归一化后四舍五入；上游 OpenCV 保存浮点图，本适配器明确编码规则 |
| 溯源 | 模型版本、权重 SHA-256、预处理版本、实际平台 git commit、输入/输出哈希、来源标识、时间、设备 |

上游测试脚本允许 Resize 到 256×256；本适配器采用更窄的“已经切好的图块”策略，不对整张 WSI 做缩放。论文未提供的物理分辨率、切块起点、组织阈值、重叠、边缘填充和拼接规则仍需补充材料/作者确认，不能由 256 像素反推扫描倍率。肺组织和肾脏模型必须分别核实。

## 环境与本地测试

已验证：Windows，Python **3.14.5**、NumPy **2.4.6**、Pillow **12.3.0**；无 PyTorch。现有环境无需重装即可运行以下测试。从平台协作包根目录执行：

```powershell
python -m unittest discover -s modules/virtual_staining/tests -v
```

本次结果：模块27项，26通过、1跳过（Windows未开放符号链接创建权限）；平台公共契约6项、注册器12项全部通过。每次模块调用的结果都会通过实际 `common.contracts.validate_result()` 校验。成功测试还通过实际 ModuleRegistry 调度，但只在合成测试夹具里设置 ready，不改变真实目录状态。

成功契约测试明确使用测试替身，只验证调度、标签传递、PNG保存和路径，不是染色模型效果。测试图像仅存在临时目录，不作为演示染色图。已检查 Python 编译；完整 app 测试在本机因缺 Gradio/ReportLab 尚不能运行，且团队要求的 Python3.11 环境尚未在本机验证，不能将当前测试说成完整平台验收。

```powershell
python -m unittest discover -s tests -p test_contracts.py -v
python -m unittest discover -s tests -p test_registry.py -v
python -m compileall -q modules/virtual_staining
```

如需重建这些无权重测试的精确依赖，在独立环境使用 `requirements-tested-io.txt`。该文件不是已验证的推理环境。

真实推理候选环境：单独建立 Python **3.10** 环境，使用官方 README 的 torch **2.0.0+cu118**、NumPy **1.24.3**、Pillow **9.4.0**；参见 `requirements-inference-candidate.txt`。这套精简环境尚未在本机安装或验证，须由集成人员先确认与平台环境的兼容性；不要升级团队全局环境。官方完整训练环境另含 torchvision、DGL 等，本适配器不执行训练入口。

## 真实权重接入

1. 取得对应组织域的可信 checkpoint、许可、版本、SHA-256、四域标签顺序及依据。训练数据/权重不纳入 Git。
2. 在仓库外创建资产 JSON，按 `asset_config.example.json` 填写，不能照搬示例的空值。权重必须包含官方 `genA2B` 状态字典；严格加载，不忽略不匹配参数，不使用随机初始化输出替代权重。
3. 启动时调用 `load_model(config)` 一次；预期的缺失/错误资产会记录为 blocked。通过 `get_manifest()` 检查状态。`run()` 不重新加载模型。
4. 由平台在当前任务工作区准备图块，调用下面的请求。适配器复用 `common.runtime.resolve_workspace_path()` 和 `common.contracts.create_success_result()`。`context.output_dir` 传工作区内独立目录的完整路径，`context.device` 必须与初始化设备字符串一致（例如 cpu 或 cuda:0）。artifact.path **相对 output_dir**（例如 `stain_<uuid>.png`），与当前 `validate_result()`、注册器和集成交付说明一致；输入仍相对 workspace_dir。

```python
from pathlib import Path
import json
import logging
from modules.virtual_staining import adapter

# asset_json 由本地配置提供，位于仓库外。
config = json.loads(Path(asset_json).read_text(encoding="utf-8"))
adapter.load_model(config)
print(adapter.get_manifest())
workspace = Path(task_workspace).resolve()
request = {
    "schema_version": "1.0", "request_id": "req-demo-001",
    "module_id": "virtual_staining",
    "inputs": {"image": {
        "path": "input/patch.png",
        "metadata": {"source_stain": config["source_stain"],
                     "tissue": config["input_tissue"]}}},
    "options": {"target_stain": selected_target_stain},
    "trace": {"dataset_id": approved_dataset_id, "sample_id": approved_sample_id}
}
result = adapter.run(request, {
    "workspace_dir": workspace, "output_dir": workspace / "output",
    "device": config["device"], "logger": logging.getLogger("platform")})
print(json.dumps(result, ensure_ascii=False, allow_nan=False))
```

该示例变量由平台提供，不能在未知组织/未知标签的情况下填猜测值。没有有效配置时 `load_model({})` + 合法图块请求应得到 `missing_asset`，artifacts 为空。

5. 同一授权样例在原始 `network_GramGAN_test.py` 与适配器中分别严格加载同一 checkpoint；先比较浮点输出，再比较编码后 PNG，登记 max_abs_error、容差、重复运行、设备和耗时。原始生成器前向返回 17 项，只取首项生成图。
6. 通过正常样例、异常样例及全平台契约测试，由集成人员验收。不得以本模块替身测试代替真实模型验证。

## 待完成

- 匹配权重、合法最小图块、数据授权、预处理补充材料和真实推理对照。
- 物理尺度确认后的 WSI 切块/拼接与异步调度；当前不支持 WSI。
- 安装后的推理环境锁定、CPU/GPU 实测耗时及内存；不做估算性承诺。
- 团队仓库已通过本机授权成功克隆并推送 `feature/virtual_staining-adapter`；资产跟进见 [Issue #2](https://github.com/3901984509cry/lung-cancer-multimodal-platform/issues/2)，代码审查见 [Draft PR #3](https://github.com/3901984509cry/lung-cancer-multimodal-platform/pull/3)。本变更不注册/启用未验收模型，不改主依赖、UI或公共目录；待集成人员审查。
