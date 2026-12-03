# PET-CT 分割模块交接单

## A. 模块身份

- 模块 ID：`petct_segmentation`
- 模块名称：PET-CT 肺肿瘤分割（论文思路复现）
- 负责人：模块负责人 B（姓名/联系方式待登记）
- 当前状态：`blocked`
- 交付 commit / PR：本地工作区变更，尚未提交
- 接口契约：1.0

## B. 功能范围

- 目标：比较 PET-only、CT-only、早期融合、晚期融合、超融合，并以 PET/CT 融合输出肿瘤 mask。
- 输入：同一检查的 CT、PET；后续还需标签/annotation 用于训练或评估。
- 输出：计划为对齐原始 CT 参考网格的标签 mask（尚未实现）。
- 当前实际行为：有 checkpoint 时运行团队复现模型并输出体素 mask；没有 checkpoint 时 manifest 标记 blocked，`run()` 返回 `module_not_ready`。
- 限制：科研复现候选，非诊断工具；未验证任何真实影像或模型输出。

## C. 代码、模型与授权

| 资产 | 来源/版本 | 位置 | 许可/授权 | 已核实 |
|---|---|---|---|---|
| 论文 | `revised version2_Ma Rongxue.pdf`，本地版本 | `D:\挑战杯`（不入库） | PDF 标示 IEEE 论文，代码再利用许可待查 | 论文任务与数据集核实 |
| 团队实现 | 本仓库 `modules/petct_segmentation/model.py` 等 | 当前功能分支 | 项目内部实现；依赖许可需审核 | 是（源码存在，功能未验证） |
| 权重 | 未提供 | 待获取 | 未知 | 否 |
| Lung-PET-CT-Dx | TCIA，论文提及 | 受控数据位置待定 | 按 TCIA 条款核验 | 否 |
| 测试样例 | 无 | 无 | 无 | 否 |

## D. 环境与启动

- Python：项目锁定环境为 Python 3.11；此模块暂不增加依赖。
- 训练/推理环境：模块依赖见 `requirements.txt`；CUDA 版本需按主机环境选择 PyTorch wheel。
- 启动训练：`python -m modules.petct_segmentation.train --data-dir <patient_npz_dir> --output <checkpoint_path> --fusion hyper --epochs 20 --device cuda`。
- 推理：通过 adapter 加载训练 checkpoint；本次未有训练数据和 checkpoint，未实际推理。
- 当前元数据核验工具：`geometry.py`，无图像 I/O 依赖。

## E. 输入与预处理

- CT/PET 配对：论文称相同 Study Instance UID 且包含两种模态；需实际按患者/Study/Series 核验。
- 论文描述：CT 转 HU、WW=1500/WL=-550；PET DICOM 校准转 SUV；PET 切片对齐 CT；x/y 到 256×256；归一化 [0,1]；32 连续切片一组、滑窗 1、零填充。
- 论文提到 XML 框和 HU 阈值/形态学生成二值 mask；精确阈值、结构元素、后处理与空间变换未从当前 PDF 确认。
- 当前实现：预处理函数覆盖 HU window、SUV 归一化、32 层分组和需人工复核的 HU+XML 弱标签；几何工具核验 shape/spacing/origin/direction/orientation。适配器仅接受已准备好的同网格 NumPy 输入，不执行方向规范化、物理配准或重采样。
- 输出 mask 与 CT 数组 shape 对齐，artifact metadata 携带 CT 几何；尚未实现 NIfTI/DICOM 写回和可视化核验。

## F. 样例与原始基准

- 样例、文件哈希、原始输出、适配对照：均无，待合法数据与模型资产。
- 禁止使用静态图、HU 阈值 mask 或手写内容冒充神经网络预测。

## G. 契约与测试

- `get_manifest()`：已声明 `blocked` 与当前限制。
- `load_model()`：缺资产时明确失败。
- `run()`：返回契约 `module_not_ready`，artifacts 为空。
- 几何专项测试此前 5 项通过；新模型各融合模式测试待执行。尚未做真实样例/缺权重完整契约测试。

## H. 指标与证据

- 论文报告 Lung-PET-CT-Dx 上五折实验；论文表中 HF DSC 为 81.00 ± 3.69，作者还说明第 4 折因统计异常从后续分析排除。
- 以上仅为论文报告，不是本项目复现结果；未核验其分折列表、数据/患者级泄漏风险或原始预测。
- 本模块当前无 Dice、HD95 或性能测量。

## I. 阻塞与下一步

1. 向作者申请官方源码、checkpoint、准确模型配置与授权，以便将团队简化 encoder 升级为论文一致实现。
2. 登记 TCIA 数据访问及可用范围；按 Study Instance UID 与 series 建立一对一 CT/PET 配对清单。
3. 获得 mask 标签具体生成代码/参数，判断 HU mask 是作者训练标签还是其他辅助区域。
4. 实现并验证 NIfTI/DICOM 读取和几何一致性检查，再实现明确的重采样/插值/逆变换；标签使用最近邻插值。
5. 按患者划分训练/验证/测试，并至少做一个真实小样本适配前后输出对照。
6. 经人工审核和团队验收前保持 blocked，不出现在 ready 在线模块列表。

## J. 交接确认

- [ ] 真实代码、权重、数据许可已核实
- [ ] 输入几何和标签协议已精确登记
- [ ] 正常/异常及缺权重测试已运行
- [ ] 原始模型与适配输出已比较
- [ ] 负责人和集成人员完成现场验收

验收结论：`退回/阻塞，等待资产和协议补齐`
