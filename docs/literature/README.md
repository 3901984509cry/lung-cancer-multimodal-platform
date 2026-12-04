# 五篇主论文的相关文献导读

整理日期：2026-12-04。共35条记录：5篇主论文、29篇相关论文、1条数据集记录。每个方向包含1篇主论文与6条相关记录。

资料用于团队阅读、研究脉络梳理和复现规划。每条包含核心思路、与项目的关系、阅读优先级及使用边界；论文结论、代码可获得性和本项目实际验证状态分别记录。

## 整理成果

| 文件 | 内容与使用方式 |
| --- | --- |
| [文献导读 PDF](五篇论文相关文献导读.pdf) | 12页完整导读，包含阅读顺序、资产核查与完整书目；可在GitHub预览或下载。 |
| [文献导读 HTML](五篇论文相关文献导读.html) | 与导读对应的网页版本；下载后用浏览器打开。 |
| [文献检索表 HTML](文献检索表.html) | 逐条对照作者、题名、方法、项目关系与使用边界；下载后可用Ctrl+F检索。 |
| [BibTeX 引用库](references.bib) | 35条UTF-8记录，可导入Zotero、JabRef或LaTeX；再按学校要求选择引用样式。 |
| [文件校验值](CHECKSUMS.sha256) | 四份整理成果的SHA-256。 |

## 建议阅读顺序

- 虚拟染色：STNHCL → GramGAN → CUT → PatchGCL/MoNCE → ANHIR。
- PET-CT分割：主论文 → 数据及分割真值 → Co-Learning → Swin-Unet/Attention U-Net → nnU-Net基线。
- 可解释早筛：EEE → SFFS与基学习器 → SHAP/LIME → 树模型解释与TCGA数据范围。
- 多模态预后：MFF-FA → 生存终点和删失 → UNI特征资产 → MCAT/CMTA → PORPOISE/MoME。
- 长尾鲁棒性：TAET → AT-BSL → Balanced Softmax → PGD/TRADES → AutoAttack及鲁棒过拟合。

## 引用与复现时需要注意

- MFF-FA已找到正式出版记录：KSEM 2025，2025-11-18在线，出版社建议引用年份为2026。Swin-Unet属于ECCV 2022 Workshops，正式出版年份为2023。
- Lung-PET-CT-Dx原始XML标注是肿瘤包围框；附加自动分割资源须独立核实，不能直接当作医生像素级分割真值或主论文的监督标签。
- MoME首作者已按原始文献订正为Conghao Xiong。
- 代码链接不代表已验证环境、许可和权重；尚未确证代码不等于断言作者没有开源。匹配数据与模型资产仍需逐项核实。
- SHAP、LIME等是模型解释方法，不自动支持生物因果结论。基准论文结果不等同本项目实测结果。

## 分类文献索引

### 虚拟染色

| 编号 | 年份 | 文献与原文入口 | 阅读位置及项目用途 |
| --- | --- | --- | --- |
| A1 | 2025 | [Patch-Wise Hypergraph Contrastive Learning with Dual Normal Distribution Weighting for Multi-Domain Stain Transfer](https://arxiv.org/abs/2503.09523) | 主论文；精读。项目虚拟染色的直接来源；生成器沿用GramGAN，新增内容主要涉及训练约束。 |
| V1 | 2023 | [Deep learning-enabled virtual histological staining of biological samples](https://www.nature.com/articles/s41377-023-01104-7) | 综述；背景。用于界定研究问题，说明STNHCL属于stain-to-stain转换，避免与未染色组织生成H&E混淆。 |
| V2 | 2020 | [Contrastive Learning for Unpaired Image-to-Image Translation](https://arxiv.org/abs/2007.15651) | 基础方法；精读。理解PatchNCE目标和图块正负样本，是阅读STNHCL训练损失的起点。 |
| V3 | 2024 | [Unsupervised Multi-Domain Progressive Stain Transfer Guided by Style Encoding Dictionary](https://ieeexplore.ieee.org/document/10388060) | 直接结构来源；精读。STNHCL明确采用其生成器；应重点阅读风格条件编码、域标签、参数结构和权重保存格式。 |
| V4 | 2024 | [Patch-wise Graph Contrastive Learning for Image Translation](https://arxiv.org/abs/2312.08223) | 直接比较方法；对照。用来解释STNHCL从两两图关系扩展到超图高阶关系的研究动机。 |
| V5 | 2022 | [Modulated Contrast for Versatile Image Synthesis](https://openaccess.thecvf.com/content/CVPR2022/papers/Zhan_Modulated_Contrast_for_Versatile_Image_Synthesis_CVPR_2022_paper.pdf) | 损失函数来源；对照。解释STNHCL为何进一步区分组织/背景，并采用双正态权重。 |
| V6 | 2020 | [ANHIR: Automatic Non-Rigid Histological Image Registration Challenge](https://ieeexplore.ieee.org/document/9058666) | 数据与评价基础；数据。核对STNHCL所用图像子集、尺度和空间对应条件；为配对图像质量评价提供背景。 |

### PET-CT分割

| 编号 | 年份 | 文献与原文入口 | 阅读位置及项目用途 |
| --- | --- | --- | --- |
| A2 | 2025 | [Enhancing Tumor Segmentation in PET-CT Scans: A Comparative Analysis of Multimodal Fusion Strategies](https://doi.org/10.1109/CSCWD64889.2025.11033530) | 主论文；精读。项目分割模块的直接设计依据；应逐项复核模态配对、几何一致性与训练标签。 |
| P1 | 2023 | [Swin-Unet: Unet-Like Pure Transformer for Medical Image Segmentation](https://link.springer.com/chapter/10.1007/978-3-031-25066-8_9) | 编码器/解码器参考；精读。可作为重建Swin分割骨干的结构参考，并用于理解patch merging与patch expanding。 |
| P2 | 2022 | [Swin UNETR: Swin Transformers for Semantic Segmentation of Brain Tumors in MRI Images](https://arxiv.org/abs/2201.01266) | 三维结构参考；对照。为三维数据读取、层次特征融合与MONAI工程实现提供参考。 |
| P3 | 2018 | [Attention U-Net: Learning Where to Look for the Pancreas](https://arxiv.org/abs/1804.03999) | 注意力门基础；基础。理解主论文解码器门控的基础，可先实现可验证的注意力门再增加多模态融合。 |
| P4 | 2021 | [nnU-Net: a self-configuring method for deep learning-based biomedical image segmentation](https://www.nature.com/articles/s41592-020-01008-z) | 强基线与预处理；对照。作为可靠分割基线及spacing、归一化、采样与后处理设计的工程参照。 |
| P5 | 2020 | [Co-Learning Feature Fusion Maps from PET-CT Images of Lung Cancer](https://arxiv.org/abs/1810.02492) | 同模态融合前作；精读。是主论文直接引用的肺癌PET-CT融合前作，比跨器官MRI方法更贴近当前任务。 |
| P6 | 2020 | [A Large-Scale CT and PET/CT Dataset for Lung Cancer Diagnosis (Lung-PET-CT-Dx)](https://www.cancerimagingarchive.net/collection/lung-pet-ct-dx/) | 数据集记录；数据。先核对可用PET-CT配对、版本及标注类型，再决定能否重建论文的训练样本。 |

### 可解释早筛

| 编号 | 年份 | 文献与原文入口 | 阅读位置及项目用途 |
| --- | --- | --- | --- |
| A3 | 2025 | [An Efficient and Explainable Ensemble-learning Framework for Early Lung Cancer Biomarkers Detection](https://doi.org/10.1109/TCBBIO.2025.3605045) | 主论文；精读。对应项目可解释早筛；输入是定义明确的分子特征表，不是CT图像或任意病理图块。 |
| E1 | 2016 | [XGBoost: A Scalable Tree Boosting System](https://arxiv.org/abs/1603.02754) | 基学习器基础；基础。理解EEE五个基学习器之一的训练与调参；适合先构建表格预测基线。 |
| E2 | 2017 | [A Unified Approach to Interpreting Model Predictions](https://proceedings.neurips.cc/paper_files/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html) | 解释方法基础；精读。用于设计平台SHAP输出及局部/总体归因展示，并理解背景数据选择的重要性。 |
| E3 | 2020 | [From local explanations to global understanding with explainable AI for trees](https://www.nature.com/articles/s42256-019-0138-9) | 树模型解释；对照。适合随机森林、XGBoost等树模型；可用来区分单例贡献图与队列层面统计。 |
| E4 | 2016 | ["Why Should I Trust You?": Explaining the Predictions of Any Classifier](https://arxiv.org/abs/1602.04938) | 解释方法基础；精读。为EEE的单病例解释提供另一条实现路线，并可比较局部归因稳定性。 |
| E5 | 1994 | [Floating search methods in feature selection](https://doi.org/10.1016/0167-8655(94)90127-9) | 特征选择基础；方法。核对EEE中SFFS的真实含义、搜索准则和停止条件，不能仅凭简称重写。 |
| E6 | 2014 | [Comprehensive molecular profiling of lung adenocarcinoma](https://www.nature.com/articles/nature13385) | 分子数据背景；数据。理解TCGA-LUAD数据类型、分子异质性和组学来源；也与预后模块相关。 |

### 多模态预后

| 编号 | 年份 | 文献与原文入口 | 阅读位置及项目用途 |
| --- | --- | --- | --- |
| A4 | 2026 | [A Multimodal Fusion Framework Employing Full-Stage Attention for Survival Prediction](https://link.springer.com/chapter/10.1007/978-981-95-3052-6_15) | 主论文；精读。项目病理-基因预后模块的直接来源，重点核对特征抽取、融合与生存损失。 |
| M1 | 2021 | [Multimodal Co-Attention Transformer for Survival Prediction in Gigapixel Whole Slide Images](https://openaccess.thecvf.com/content/ICCV2021/html/Chen_Multimodal_Co-Attention_Transformer_for_Survival_Prediction_in_Gigapixel_Whole_Slide_ICCV_2021_paper.html) | 直接比较方法；精读。理解病理图块集合、基因分组与跨模态注意力的直接起点。 |
| M2 | 2022 | [Pan-cancer integrative histology-genomic analysis via multimodal deep learning](https://pmc.ncbi.nlm.nih.gov/articles/PMC10397370/) | 队列级多模态前作；对照。帮助理解多队列评估、模态互补及归因展示，是主论文直接引用的比较路线。 |
| M3 | 2023 | [Cross-Modal Translation and Alignment for Survival Analysis](https://openaccess.thecvf.com/content/ICCV2023/papers/Zhou_Cross-Modal_Translation_and_Alignment_for_Survival_Analysis_ICCV_2023_paper.pdf) | 直接比较方法；精读。作为模态对齐阶段的关键对照，帮助设计MFF-FA的消融与统一评测。 |
| M4 | 2024 | [Towards a general-purpose foundation model for computational pathology](https://www.nature.com/articles/s41591-024-02857-3) | 病理特征资产；资产。En-UNI的病理特征提取基础，需核对图块尺度、图像变换、特征维度和预训练权重版本。 |
| M5 | 2024 | [MoME: Mixture of Multimodal Experts for Cancer Survival Prediction](https://arxiv.org/abs/2406.09696) | 多阶段融合对照；对照。用于理解多阶段融合与动态门控，形成对MFF-FA全阶段注意力的对照。 |
| M6 | 1972 | [Regression Models and Life-Tables](https://doi.org/10.1111/j.2517-6161.1972.tb00899.x) | 生存分析基础；基础。理解预后终点、删失、风险排序和基线模型，避免把生存风险当作普通分类概率。 |

### 长尾鲁棒性

| 编号 | 年份 | 文献与原文入口 | 阅读位置及项目用途 |
| --- | --- | --- | --- |
| A5 | 2025 | [TAET: Two-Stage Adversarial Equalization Training on Long-Tailed Distributions](https://openaccess.thecvf.com/content/CVPR2025/html/Yu-Hang_TAET_Two-Stage_Adversarial_Equalization_Training_on_Long-Tailed__Distributions_CVPR_2025_paper.html) | 主论文；精读。项目长尾鲁棒性的直接来源；HARL是此论文内部方法，不另算一篇独立论文。 |
| T1 | 2018 | [Towards Deep Learning Models Resistant to Adversarial Attacks](https://arxiv.org/abs/1706.06083) | 对抗训练基础；基础。理解PGD攻击、内外层优化和扰动预算，是阅读TAET的基础。 |
| T2 | 2019 | [Theoretically Principled Trade-off between Robustness and Accuracy](https://proceedings.mlr.press/v97/zhang19p.html) | 经典对照；对照。作为TAET的重要对照与训练实现参考，说明干净精度和鲁棒性可能存在权衡。 |
| T3 | 2024 | [Revisiting Adversarial Training Under Long-Tailed Distributions](https://openaccess.thecvf.com/content/CVPR2024/html/Yue_Revisiting_Adversarial_Training_Under_Long-Tailed_Distributions_CVPR_2024_paper.html) | 直接比较基线；精读。TAET直接比较的AT-BSL来源，应先跑通此基线并对齐训练/攻击配置。 |
| T4 | 2020 | [Reliable evaluation of adversarial robustness with an ensemble of diverse parameter-free attacks](https://proceedings.mlr.press/v119/croce20b.html) | 攻击评价协议；精读。用于TAET与基线的统一攻击评估，重点检查epsilon、输入边界与模型包装。 |
| T5 | 2020 | [Balanced Meta-Softmax for Long-Tailed Visual Recognition](https://arxiv.org/abs/2007.10740) | 类别均衡损失；基础。解释AT-BSL中的损失函数来源，帮助区分类别均衡与对抗训练的贡献。 |
| T6 | 2020 | [Overfitting in adversarially robust deep learning](https://proceedings.mlr.press/v119/rice20a.html) | 训练机制依据；方法。理解TAET分阶段训练的动机，并规范验证集选模和训练曲线记录。 |

## 来源和更新

书目信息依据出版社、会议官网、作者公开稿和DOI注册信息整理。完整作者、出处、DOI和代码线索见PDF/HTML及BibTeX。原始论文全文通过外部链接访问，仓库中的PDF是团队原创导读。

第三方论文、代码、权重和数据分别适用各自许可；本目录的整理不改变其权利。建议通过PR更新条目，并同时维护导读、检索表、引用库与文件校验值。
