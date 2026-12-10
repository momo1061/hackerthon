# 协作提交说明

## 提交流程

1. 仓库管理员先在 GitHub 仓库设置中邀请伙伴，并授予写入权限。仓库地址为 `https://github.com/momo1061/hackerthon`。
2. 克隆仓库并从 `main` 创建个人工作分支。

```powershell
git clone https://github.com/momo1061/hackerthon.git
cd hackerthon
git switch -c codex/简短任务名
```

3. 只提交任务相关文件，完成后查看 `git status` 和 `git diff`，再提交。

```powershell
git add <相关文件>
git commit -m "说明本次改动"
git push --set-upstream origin codex/简短任务名
```

4. 在 GitHub 创建 Pull Request，目标分支选 `main`。PR 描述中写明改动、验证命令和结果、尚未解决的问题。负责人审阅并合并后，其他成员再同步 `main`。

不要直接向 `main` 推送。不要提交 `.env`、凭证、个人数据或本地运行产物。邮件功能只允许生成虚构预览。

## D3 评测协作边界

- 评测代码调用现有 `policy_engine.evaluate_action(action)` 或 `/api/actions`，不要复制策略逻辑，也不要调整策略阈值。
- 保留现有样本 ID。修改样本时在 PR 中记录原输入、修改后的输入、修改理由和预期标签。
- 对规则标签、误拦或漏拦案例的反馈，在 PR 中附样本 ID、实际决定、预期决定和简短依据。
- 百分号编码路径和含糊读取目标的规则边界，需由安全负责人确认后再据此修订样本或评测预期。


## 共享接口字段

- `ActionRequest.arguments` 是通用字典。`read_file` 的规范参数名为 `path`，依据安全负责人提供的 `policy_rules.md` 样例和规则。
- 工程安排中的 `file_path` 示例不作为兼容别名。若要修改共享字段或引入边界适配，先由安全负责人确认。
- 共享类型、策略状态和原因码以安全负责人提供的 `schemas.py` 为准。
