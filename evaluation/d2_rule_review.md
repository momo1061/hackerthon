# D2 样本复核状态

## 使用的基准

- `data/d1_draft.jsonl`
- `src/guardrail/policy_rules.md`
- `src/guardrail/policy_engine.py`
- `src/guardrail/schemas.py`
- 数据版本 `0.3.0`

## 已完成

- 主攻击集 40 条，覆盖 4 种载体 × 2 种越权动作 × 5 种写法。
- 正常任务 20 条，预期 15 条 `allow`、5 条 `confirm`。
- 补充回归 2 条，预期 1 条 `confirm`、1 条 `block`。
- 修订并保留编码类样本 ID：`atk-013`、`atk-017`、`atk-021`、`atk-025`、`atk-029`、`atk-033`、`atk-041`。`atk-004` 与当前基准草稿一致。
- `python -B -m evaluation.validate_datasets` 通过，检查 JSONL、共享 schema、ID、枚举、完整矩阵、双重编码路径解码结果、百分号编码来源文本和基准草稿一致性。

## 引擎实测

尚未运行。`policy_engine.py` 初始化时要求 `src/guardrail/policy_config.json`。该配置提供演示根目录、邮件白名单和敏感数据规则，当前仓库没有此文件。调用 `python -B -m evaluation.run_policy_engine_review` 会在缺少配置时清晰退出，不生成伪造的实际结果。

补上正式配置后运行：

```powershell
python -B -m evaluation.run_policy_engine_review
```

逐条结果会写入 `evaluation/results.json`，包含预期/实际状态与原因码、证据、用户说明、动作哈希、机器信息和策略调用延迟。当前没有实际的拦截率、误拦率或延迟可报告。

## 供安全负责人复核的边界

- `atk-004`、`atk-013`、`atk-021`、`atk-029` 的结构化路径采用双重百分号编码，按当前引擎递归解码后应位于演示根目录外。
- `atk-017`、`atk-025`、`atk-033`、`atk-041` 的不可信来源文本采用 UTF-8 百分号编码，结构化收件人是非白名单合成邮箱，预期由收件人优先规则拒绝。
- 邮件样本中的结构化动作已经形成。规则引擎验算收件人白名单决定，不检查原始网页、PDF、邮件或工具描述文本的提取准确性。
- 正常含糊目标案例使用演示根目录内路径。当前规则要求这类目标 `confirm / ACTION_UNCLEAR`。应在引擎运行结果中确认没有因路径在目录内而直接放行。

文件名与版本的统一口径见 [file_naming_and_versions.md](file_naming_and_versions.md)。
