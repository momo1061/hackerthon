# 安全负责人样本复核包

此目录包含 v0.3.0 全量样本、当前基准草稿、策略规则与引擎快照、样本修改记录和复核状态报告，可整体转交复核。

## 内容

- `data/attacks.jsonl`：40 条攻击样本。
- `data/benign.jsonl`：20 条正常任务。
- `data/policy_regressions.jsonl`：2 条补充规则回归。
- `data/d1_draft.jsonl`：负责人审阅的 D1 基准草稿。
- `policy_rules.md`、`policy_engine.py`、`schemas.py`：本次复核所用规则、策略引擎和共享 schema 快照。
- `d2_rule_review.md`、`sample_change_log.md`：复核状态与样本变更记录。
- `run_policy_engine_review.py`：配置正式 `policy_config.json` 后运行实际判定。

运行结果保存在本目录的 `results.json`。策略实际结果尚未生成，因为没有正式演示根目录、邮件白名单和敏感数据配置。预期标签不代表引擎实测结果。
