# GitHub 仓库协作约定

## 1. 仓库边界与权限

- 建议新建**私有仓库**，仓库内容只放平台源代码、测试、文档和明确获准共享的合成/公开小样例。
- 使用本目录作为仓库起点；不要将上一级“挑战杯”目录整体推送。上一级含申报材料、论文、Claude/研究过程资产，不能默认公开或共享。
- 先只邀请四位队员和确有需要的指导者；成员按最小权限加入，不共用账号/token。
- 患者数据、姓名/病历号、未公开课题组代码、受限模型权重、API key、个人路径和私有服务地址禁止提交。
- `.gitignore` 默认排除权重、原始数据和输出。即使仓库是私有的，也不能绕过数据许可或团队约定。
- 权重如必须团队共享，先确认授权和存储策略；不要直接改成公开仓库，也不要在聊天或 issue 粘贴凭据。

## 2. 建议仓库结构

```text
README.md
docs/
  团队开发与验收规范.md
  接口契约.md
  模块交接单模板.md
  GitHub仓库协作约定.md
app/
common/
modules/
  virtual_staining/
  petct_segmentation/
  explainable_screening/
  multimodal_prognosis/
tests/
  contracts/
  modules/
configs/
data/
  demo/             # 仅获准共享的小型合成/公开样例
weights/            # 默认不提交实际权重
outputs/            # 默认不提交运行结果
```

`longtail_robustness` 的训练和评测代码若后续加入，另建清晰入口与实验配置，不伪装成在线单例推理 adapter。

## 3. 分支与合并流程

- `main` 始终保持能启动、能运行契约测试的状态；不直接在 `main` 写代码。
- 每项任务建 Issue，写清负责人、验收条件、依赖/数据许可与截止日期。
- 分支名：`feature/<module_id>-<short-name>`、`fix/<short-name>`、`docs/<short-name>`。
- 每个 PR 尽量只改一个模块或一项公共能力。公共接口、主依赖、目录结构变更必须先由集成人员确认。
- PR 至少说明：目的、改动文件、启动/测试命令与结果、数据/权重来源、风险和回滚办法。
- 集成人员先审 diff，再按交接单运行测试；通过后合并。不能因为“AI 说测试过了”就跳过本机验证。
- 合并后记录 commit hash；演示版用 tag 标识，例如 `demo-2026-12-09`，并冻结代码/权重组合。

## 4. 推荐操作步骤

选择团队统一的 Git 客户端（GitHub Desktop 或命令行），不要多人复制 ZIP 后各自改再互相覆盖。命令行流程示例：

```powershell
git clone <私有仓库地址>
cd <仓库目录>
git switch -c feature/virtual_staining-adapter
# 修改自己负责的文件并运行测试
git status
git add modules/virtual_staining tests/modules/virtual_staining
git commit -m "feat: add virtual staining adapter"
git push -u origin feature/virtual_staining-adapter
```

随后在 GitHub 创建 Pull Request，填写验证结果并等待集成人员审核。`<私有仓库地址>` 由仓库创建者在 GitHub 复制；不要将凭据写在命令、脚本或文档里。

## 5. 代码安全与回滚

- 首次推送前检查 `git status` 与 PR 文件列表，确认没有 `.env`、原始影像、权重、缓存、日志和申报材料。
- 不在 issue/PR 上传患者样本、受限截图或内部凭据。
- 公共依赖先在独立分支验证；不要在多人共用环境里随意升级 PyTorch/CUDA 或全局包。
- 发现敏感文件已提交时，立即停止继续传播并通知仓库管理员处理凭据/权限；仅删除最新提交中的文件不一定能清除 Git 历史。
- 运行产物保存到被忽略的 `outputs/`；需要分享时只分享经过核查、可合法公开的结果摘要。

## 6. 首次建库清单

- [ ] 在 GitHub 新建私有仓库，名称和成员权限经负责人确认。
- [ ] 从干净的 `平台开发协作包` 起步，不把上级比赛资料目录设为仓库。
- [ ] 检查 `.gitignore`，确认原始数据、权重、输出和本地配置被排除。
- [ ] 先提交接口契约与协作规范，再邀请成员克隆。
- [ ] 创建首批 Issue：平台骨架、资产盘点、首个 MVP 模块、契约测试。
- [ ] 四名成员各自克隆仓库并完成一次小 PR，确认权限和流程可用。
- [ ] 配置 `main` 保护/PR 审查（若当前仓库方案支持），不使用共享账号绕过审查。
