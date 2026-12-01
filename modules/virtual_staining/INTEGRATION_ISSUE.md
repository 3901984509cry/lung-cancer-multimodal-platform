# 虚拟染色图块接入与 STNHCL 资产

已登记：[Issue #2](https://github.com/3901984509cry/lung-cancer-multimodal-platform/issues/2)；实现候选见 [Draft PR #3](https://github.com/3901984509cry/lung-cancer-multimodal-platform/pull/3)。以下为资产与集成验收清单。

负责人：虚拟染色模块成员；协作：集成人员、课题组权重提供者。资产盘点日期：2026-12-01。

请求集成人员确认的模块定义：module_id=virtual_staining；输入名 image；metadata.source_stain/tissue；options.target_stain；输出 generated_image。采用既有公共结构，不新增公共顶层必填字段。本地适配候选已完成，待团队确认后接入主平台。

验收：

- [x] 明确平台仓库地址与本机读写权限，建立feature/virtual_staining-adapter。
- [ ] 取得肺组织 checkpoint、四域标签、输入尺度与预处理证据、许可及 SHA-256。
- [ ] 核实一张可合法共享或安全获取的 256×256 RGB 演示图块。
- [ ] 先确认独立推理环境与主平台依赖的兼容性，不擅自修改主依赖。
- [ ] 原始测试网络与适配器严格加载同权重，记录浮点/PNG 对照、容差、设备和耗时。
- [ ] 平台公共契约、真实正常输入与失败输入通过；人工审核后决定启用状态。

需要集成人员核对：接口契约文档示例称artifact.path相对workspace，但当前runtime/validator和集成交付说明以output_dir为根。本模块对齐实际代码，已通过合成图像的真实公共结果/注册器校验；建议统一公共文档。本模块PR不改公共层。

若到盘点时仍缺权重，模块保持 blocked，当前交付只算资产核查与适配准备；从头训练需另列训练数据、划分、实验预算和复现范围，不能用随机权重代替。
