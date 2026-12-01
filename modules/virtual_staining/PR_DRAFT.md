# PR 内容与验证说明

已创建 [Draft PR #3](https://github.com/3901984509cry/lung-cancer-multimodal-platform/pull/3)，关联 [Issue #2](https://github.com/3901984509cry/lung-cancer-multimodal-platform/issues/2)。

feat: add guarded STNHCL patch adapter and asset audit

当前协作包没有虚拟染色适配器，也没有匹配的模型权重。此变更在模块目录内提取官方 Apache-2.0 推理生成器并提供契约 v1.0 适配层；合法输入在缺资产时明确返回 missing_asset，避免未加载模型生成结果。

输入限定为 256×256 RGB 图块，严格校验路径、组织/染色元数据、目标标签和权重 SHA-256；真实推理路径使用严格状态字典、batch=1、eval/inference_mode，结果为 PNG 与溯源字段。保留上游许可证、版本和修改说明，附资产核查、环境候选及交接单。

验证：Windows / Python3.14.5 / NumPy2.4.6 / Pillow12.3.0；模块27项中26通过、1项因Windows符号链接权限跳过；公共契约6项、注册器12项全部通过；Python编译通过。所提取4个类及gram_matrix与上游AST一致。成功契约测试使用明确的测试替身，并通过实际ModuleRegistry和validate_result校验。

限制：无真实checkpoint、无PyTorch环境、无真实输出对照/性能/指标；不实现WSI/UI。模块保持blocked，实际catalog不变；即便加载成功也仅experimental。完整平台测试在本机缺Gradio/ReportLab，基线修改前已因缺依赖失败；团队Python3.11环境仍需CI/集成人员验证。人工审核和真实资产验收后才能启用。

改动范围：仅 modules/virtual_staining/。不改公共接口、主依赖和其他模块。回滚：移除该目录或回退此功能提交；未写入任何全局配置。

公共层接入：复用create_success_result和resolve_workspace_path；task_type对齐image_translation；artifact.path按现有validator相对output_dir。接口契约旧文档示例与实际代码存在路径基准差异，已在交接单记录，交由集成人员统一。

远程分支与源码提交已推送；PR保持draft，未合并。以PR的Commits与Checks查看最终提交及持续集成结果。
