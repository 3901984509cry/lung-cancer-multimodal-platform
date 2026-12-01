# 虚拟染色模块交接单

## A. 模块身份

- 模块 ID / 名称：`virtual_staining` / STNHCL 虚拟染色。
- 负责人：虚拟染色模块成员（姓名由团队填写）。
- 状态：**blocked**，尚未通过真实权重验收。
- 日期 / 公共契约：初查2026-11-30，接入2026-12-01 / v1.0。
- 目标仓库：`3901984509cry/lung-cancer-multimodal-platform`，已通过本机授权克隆；基线main=`1fef4fa`。
- 交付分支：`feature/virtual_staining-adapter`；首个源码提交 `0f0a4f60ffb92a8044a0fa23074b6086b87f0e23`；后续文档补充以PR的Commits核查。
- 资产任务：[Issue #2](https://github.com/3901984509cry/lung-cancer-multimodal-platform/issues/2)。
- 待人工审查：[Draft PR #3](https://github.com/3901984509cry/lung-cancer-multimodal-platform/pull/3)，未合并。

## B. 功能范围

- 已完成：资产核查、官方最小推理生成器提取、三函数适配器、严格图块输入/输出处理与无权重测试。
- 输入：已切好的单页 256×256、8 位 RGB PNG/JPEG/TIFF；来源染色及组织类型；指定目标染色。
- 输出：若资产齐备则为同尺寸 RGB PNG 与统一结果/溯源；缺资产时 missing_asset，无 artifact。
- 不支持：WSI、自动切块/拼接、未染色图像、灰度/透明/多页图、未经核实的组织域或目标、batch>1。
- 在线候选模块；不输出诊断/治疗结论。生成效果尚无本团队实验验证。

## C. 代码、权重与授权

| 资产 | 来源/版本 | 位置 | 许可 | 核实状态 |
|---|---|---|---|---|
| 推理生成器 | Whywwwzzzg/STNHCL；commit ae5e6af89c9930f888388310827f38ea0892412e | vendor/generator.py | Apache-2.0，vendor/LICENSE | 所选类/函数 AST 与原文件一致；未执行神经网络 |
| 来源记录 | 固定版本的文件 blob SHA | vendor/UPSTREAM.json | 随原许可证 | 已记录 |
| checkpoint | 未提供；README 无下载说明 | 仓库外受控位置待定；配置键 checkpoint_path | 未知/待权重提供者确认 | 未核实 |
| 权重哈希 | 未知 | 配置键 expected_sha256 | 不适用 | 待取得文件后计算 |
| 权重专属域/标签 | 未提供 | input_tissue、source_stain、target_labels、label_mapping_evidence | 待确认 | 不照搬肾脏示例到肺 |
| 演示图块 | 未提供 | 待确认 | 数据许可待确认 | 未核实 |
| 测试图像 | NumPy 固定种子生成的随机 RGB 数组 | unittest 临时目录 | 团队自生成测试夹具 | 不具有病理意义，不作为染色演示 |

团队可按随附许可使用提取源码并保留原始归属及修改说明。代码许可不代替权重/数据授权；论文 PDF、申报材料、外部审阅副本没有复制进模块。权重/数据的团队共享、视频展示和公开分发权限仍待提供者确认。

## D. 环境与调用

- 已验证无权重测试：Windows / Python3.14.5 / NumPy2.4.6 / Pillow12.3.0；见 requirements-tested-io.txt。
- 真实推理候选：独立 Python3.10、torch2.0.0+cu118、NumPy1.24.3、Pillow9.4.0；见 requirements-inference-candidate.txt，尚未安装验证。
- 原作者环境：RTX3090；不把作者硬件/论文指标写作平台实测。
- 模块测试（从平台根目录）：`python -m unittest discover -s modules/virtual_staining/tests -v`。
- 启动时 `load_model(config)` 一次；预期缺资产时不抛异常，而将 manifest 保持 blocked，run 返回结构化错误。
- 原始完整入口未运行：有语法错误、固定训练目录与测试网络切换问题，见 ASSET_AUDIT.md。
- 真实基准应直接使用固定版本 network_GramGAN_test.ResnetGenerator，严格加载同一 genA2B，并取前向返回首项。具体请求调用见 README。
- 设备与耗时/显存：尚未实测。模型不在推理时联网下载。

## E. 输入与预处理

- 输入名 image；metadata.source_stain、metadata.tissue；唯一选项 target_stain。
- 图片形状 HWC=256×256×3、RGB、uint8；拒绝非法路径、非独立输出目录、文件损坏、错误尺寸/通道、多页、异常 EXIF 方向。
- 浮点转换：ToTensor 等价 `/255`，再 `(x-0.5)/0.5`，NCHW=[1,3,256,256]；不做颜色归一化、ICC 转换或自动旋转。
- 模型：ngf64，实际8块；目标标签 [1,1,4] one-hot；batch1；推理加锁防止原网络实例属性并发覆盖。
- 输出：首个返回张量需 [1,3,256,256]、有限且在[-1,1]容差内；反归一化、round 到 uint8、RGB PNG；每次使用唯一文件名，不覆盖输入。
- 来源边界：归一化/结构来自官方测试代码；严格拒绝非256图块、元数据输入、PNG明确舍入为团队适配策略。上游使用 Resize 与 OpenCV 浮点保存，真实对照时必须记录差异。
- MPP/倍率、WSI采样、前景筛选、边缘/重叠、拼接：未知，待补充材料；不得据此自动切块。

## F. 样例与原始基准

- 真实最小样例、许可、输入哈希、原始模型输出、平台输出：均待取得资产后填写。
- 当前只做合成数组输入输出处理和测试替身契约检查，不能声称已复现真实染色。
- 所提取 ResnetGenerator、ResnetGramGANBlock、GramLIN、ILN、gram_matrix 的 AST 已与上游核对相同；不代替浮点输出一致性验证。
- 下一阶段记录同图块同权重的浮点 max_abs_error、PNG差异、设备、容差和重复运行结果；推理不使用随机增强。

## G. 契约与测试（2026-12-01）

| 类型 | 实际结果 | 结论 |
|---|---|---|
| manifest / JSON | blocked，契约字段可序列化 | 通过 |
| 正常真实模型输入 | 无权重，未执行真实生成器 | 待验收 |
| 正常契约调度 | 明确的 identity 测试替身；标签传递、PNG可读/尺寸/颜色、哈希、无输入覆盖 | 通过，仅软件管线 |
| 合法图块但缺配置/权重 | missing_asset，无输出文件 | 通过 |
| 缺字段/文件/元数据 | 明确错误码，无输出 | 通过 |
| 错格式/尺寸/通道/多页/损坏 | invalid_input | 通过 |
| 非法选项、重复标签索引、哈希不符 | 结构化错误，未进入反序列化 | 通过 |
| 组织域不匹配 | 在模型调用前拒绝 | 通过 |
| 路径逃逸/绝对路径/输出重叠 | 拒绝 | 通过 |
| 符号链接逃逸 | 当前Windows未授权创建符号链接，测试跳过 | 待在允许环境补跑 |
| 所有模块 Python 源码 | ast.parse 成功 | 通过 |
| 真实环境/权重严格加载/CPU或GPU/参考对照 | 未运行 | 待验收 |

unittest 汇总：模块 **Ran 27 tests; OK (skipped=1)**，即26通过、1跳过；实际公共契约6项、注册器12项全部通过。成功结果还通过真实ModuleRegistry调度与artifact文件存在性校验，artifact.path相对output_dir；只在测试夹具中设置ready。完整平台app测试因本机缺Gradio/ReportLab尚未运行，基线在引入本模块前同样失败；团队指定的Python3.11尚未本机验证。

## H. 指标与证据

- 未进行训练/验证/测试划分，未计算 CSS、SSIM、PSNR、LPIPS、FID、KID 或下游指标。
- 论文数据集与指标只能作为引用，不能充当团队新实验；草稿与论文 Table I 的差异见 ASSET_AUDIT.md。
- 本交付不支持“临床有效”“完整论文复现”“已支持全切片”“肺组织权重已可用”的表述。

## I. 接手事项

1. 已读取目标平台仓库的规范和公共层；通过功能分支提交单模块PR，等待集成人员人工审核，不能直接合入main。
2. 模块负责人向课题组取得匹配权重、四域标签、训练输入尺度/补充材料、许可、合法样例；2026-12-01盘点未知项。
3. 集成人员确认 INTEGRATION_ISSUE.md 中的模块输入/输出及依赖方案。
4. 权重齐备后运行原始生成器与适配器基准、真实正反例和平台契约；登记完整实测环境/耗时。
5. WSI单独排期，明确尺度/坐标/前景/边缘与拼接规则后实现。当前首要目标是一个真实图块闭环。

## J. 交接确认

- [x] 只在模块目录内新增文件，未提交材料、患者数据、checkpoint 或缓存。
- [x] 来源、许可证、固定版本、已知问题与未验证项已登记。
- [x] 无权重软件测试可重复运行；测试替身与真实模型结果明确区分。
- [ ] 权重/数据/完整推理环境可复建。
- [x] 远程功能分支、Issue #2、Draft PR #3及首个源码commit均可核查，未合并主分支。
- [ ] 向集成人员演示真实正常流程和失败流程。
- [ ] 集成人员通过验收并允许启用。

验收结论：**待验收，保持 blocked**。负责人/集成人员姓名及真实资产信息由团队补齐。
