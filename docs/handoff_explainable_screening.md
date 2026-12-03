# 可解释早筛模块交接单

## 模块与范围

- 负责人为李博轩，模块 ID 为 `explainable_screening`，接口版本为 `1.0`。
- 2026-12-01 的状态为 `blocked`。当前交付可用于接口联调，待原始模型和样例通过核对后再启用真实推理。
- 首版面向 EEE 的 RNA-seq 分类，计划返回类别、定义明确的模型分数及单样本模型解释。甲基化分支及多方法一致性矩阵留待对应资产齐备后验证。
- 平台集成和交付 commit 或 PR 待团队确认。

## 资产与授权

| 资产 | 核实结果 | 接入所需 |
| --- | --- | --- |
| 论文与实验实现 | 已核对作者仓库 `5b3adba56b45b97b5083c836895a9482753509c5` 的 RNA-seq Notebook。Notebook 从 `./RNA_seq.csv` 读入带 `Group` 的数据，再训练及评估分类器。该提交未检出独立许可证文件 | 确认训练配置及可独立调用的原始推理入口，记录团队使用授权 |
| 数据输入 | 作者仓库该提交未包含 `RNA_seq.csv`。原始读数语句在本地返回 `FileNotFoundError`。同时核对了甲基化分支，仓库预览表只有 10 行且全部为同一标签，训练 Notebook 读取的是另一个 `clean-data.csv` | 优先提供获准的基准样例和原始输出。如需按 Notebook 重训，再提供对应训练矩阵、标签及划分信息 |
| 模型与预处理 | 未取得可核对的已拟合投票模型和训练时固定的完整预处理状态 | 导出的模型与自定义估计器模块、每个基学习器的特征顺序、类别映射、缩放参数和环境版本。登记模型版本及 SHA-256 |
| 演示样例 | 当前仅有自动生成的接口测试夹具 | 一条去标识且获准使用的输入，提供特征单位、缺失规则、原始类别及分数或票型、一个可核对的解释结果 |

公开 Notebook 本次用于核对依赖与输入，平台适配器为本地实现。解释需标明具体目标。如果选用论文中的单个基学习器解释，应显示该学习器名称；若展示整个集成的解释，应以实际集成预测为解释目标。结果按模型归因或模型扰动记录，`supports_causal_claim` 为 `false`。

[EEE 论文](https://pubmed.ncbi.nlm.nih.gov/40892648/) · [作者 RNA-seq 实验目录](https://github.com/Shelly1229/lung-cancer-prediction-and-explainable-analysis/tree/main/TCGA-RNA-seq)

## 接口、环境与验证

`modules/explainable_screening/adapter.py` 提供 `get_manifest()`、`load_model()` 和 `run()`。联调约定为 `inputs.gene_expression`，`modality` 为 `RNA-seq`，格式为 `.csv`，路径相对于任务工作区。当前只检查请求结构和文件元信息，正式特征字段、维度、单位、缺失规则及预测阈值待与训练资产核对。当前入口仅接受空 `options`。

在平台源码根目录执行以下命令。联调适配器只依赖 Python 标准库和平台现有契约，已在 Python 3.12.14 和 3.13.15 下验证。项目指定的 Python 3.11 环境及模型依赖待核对。

```powershell
python -B -m unittest discover -s tests -p "test_lbx_adapters.py" -v
```

| 用例 | 已验证的适配器行为 |
| --- | --- |
| 结构和路径有效 | 返回 `missing_asset`，附请求标识与溯源，预测为空 |
| 缺输入 | 返回 `MISSING_REQUIRED_INPUT` |
| 模态、声明格式或后缀错误 | 返回 `INVALID_INPUT_MODALITY` 或 `UNSUPPORTED_INPUT_FORMAT` |
| 路径越界或文件缺失 | 返回 `INVALID_INPUT_PATH` |
| 未支持的选项 | 返回 `UNSUPPORTED_OPTIONS` |

## 接手与验收

李博轩对接 EEE 资产持有人，优先取得可直接推理的模型与同一条基准输入。先调用原始实现存档类别、分数或票型，以及解释的目标和输出，再用适配器复跑同一输入。集成人员核对输出语义、一致性、版本及模型哈希后，决定启用状态。当前真实推理和性能复验待完成。
