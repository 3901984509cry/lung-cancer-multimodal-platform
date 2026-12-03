# PET-CT 肿瘤分割（复现适配状态）

状态：`blocked`（权重和数据未核验）。团队已实现论文启发的多模态网络、训练入口、预处理工具和统一适配器；尚未实现 DICOM/NIfTI I/O 与物理空间配准，也未做真实数据推理。

## 论文依据

- Rongxue Ma, Jian Liu, “Enhancing Tumor Segmentation in PET-CT scans: A Comparative Analysis of Multimodal Fusion Strategies”。本地论文：`revised version2_Ma Rongxue.pdf`（不复制进代码仓库）。
- 论文比较 PET-only、CT-only、early fusion、late fusion 和 hyper-fusion；摘要描述 Swin Transformer encoder 与 attention-gated decoder。论文数据为 TCIA Lung-PET-CT-Dx，CT/PET 以 Study Instance UID 配对，病灶标签由论文作者按 HU 阈值和形态学操作生成。
- 当前提供的 PDF 未发现作者代码仓库、checkpoint 下载链接或可直接复现的 mask 参数表。本模块是团队按论文思路独立实现的研究复现候选，并非作者原始代码，不能声称复现论文指标。

## 团队复现模型

`model.py` 实现 PET-only、CT-only、early、late、hyper 五种设置，包含双路编码、逐尺度跨模态注意力（hyper）、attention-gated skip decoder，以及 Dice + focal loss。论文使用 Swin Transformer；当前为保证低依赖和可训练性采用残差卷积编码器，是结构简化，不能等同原论文网络。

`train.py` 接受已经完成患者级拆分和预处理的 `.npz` 文件，键为 `pet`、`ct`、`mask`，形状均为 `(N,H,W)`，按切片批次训练并保存 checkpoint。禁止相邻切片跨患者划分。

```powershell
python -m modules.petct_segmentation.train --data-dir <patient_npz_dir> --output <checkpoint_path> --fusion hyper --epochs 20 --device cuda
```

适配器输入为已校准并物理配准的 PET/CT 三维 `.npy`，以及说明同一 study 和两者空间元数据的 JSON。适配器不做隐式重采样；输出是 CT voxel grid 上的二值 `.npy`，artifact metadata 带 CT 几何供调用方写回影像格式。无 checkpoint 时不生成预测。

## 当前核验工具

`geometry.py` 检查三维数组元数据的 shape、spacing、origin、direction、orientation，要求调用方提供显式同检查配对 ID，并可拒绝 mask 中未登记标签值。几何不一致时只报告 mismatch，不自动重采样。工具只核验元数据，不读取/转换影像，也不证明 PET/CT 在解剖学上已配准。

平台调用接口：

```python
from modules.petct_segmentation.adapter import get_manifest, load_model, run
```

`load_model()` 当前明确失败；`run()` 返回 `module_not_ready`，不输出 mask。模块只有在源码/架构配置、权重、合法样例、配对规则、标签协议、预处理、输出几何回写全部确认后，才进入训练/推理接入。

## 论文预处理记录（尚未实现）

论文写明：筛选包含肿瘤的 CT 切片；PET 切片按 CT 空间位置匹配；x/y 重采样至 256×256；CT 转 HU 并按 WW=1500、WL=-550 窗宽窗位处理；PET 用 DICOM 校准标签转 SUV；两模态归一化至 [0,1]；连续 32 张切片成组，相邻组滑动 1 张，不足处零填充。论文还描述 XML 框位置和以 HU 范围加形态学步骤生成二值 tumor masks，但本文提供版本中具体阈值、形态核参数、完整方向/spacing 变换与 3D 输出还原规则不充分。

这些规则只能作为待核查复现线索。`ct_window_hu` 与 32-slice 分组已实现；SUV 上限应由训练集预先固定。`make_binary_mask` 用 XML 框与 HU 阈值生成弱标签，其默认阈值是显式团队假设，需作者协议核对；绝不能当作模型预测或临床真值。

## 阻塞项

1. 获取并核验论文作者源码及许可证，或登记团队独立复现实现。
2. 获取经许可的 Lung-PET-CT-Dx 数据；以 Study Instance UID/series 规则建立 CT/PET/annotation 配对，不跨患者拼接。
3. 获取补充材料或作者确认：SUV 计算、方向规范、物理空间匹配、mask 阈值/形态学参数、按患者划分策略、32-slice 张量轴顺序。
4. 确认 CT/PET/标签同一参考网格；定义插值类型（影像连续值、标签最近邻）与逆变换，把预测 mask 以原始 CT 几何保存并检查覆盖范围。
5. 确认 checkpoint 与模型/配置匹配，记录 SHA-256；选合法最小样例对照原始实现和适配器输出。
6. 之后再登记训练/验证计划并报告患者级 Dice、Precision、Recall 等；不得用切片级随机拆分制造泄漏。

## 运行

在仓库根目录使用 Python 3.11：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s modules\petct_segmentation\tests -v
```

真实影像和权重不应提交到 Git；沿用根目录 `.gitignore`。
