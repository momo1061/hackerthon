# 文件命名与版本基准

为避免汇总时混用旧稿与当前文件，后续统一使用以下不带版本后缀的路径。当前有效内容已经归并到这些路径。

统一仓库为 [momo1061/hackerthon](https://github.com/momo1061/hackerthon)。评测资料现已归档到该仓库的 `feat/evaluation-dataset` 工作分支。

| 原带版本后缀名称 | 当前统一名称 | 用途 |
| --- | --- | --- |
| `d1_draft_ver1.jsonl` | `data/d1_draft.jsonl` | 安全负责人审阅过的 D1 基准样例，共 13 条。 |
| `policy_rules_ver1.md` | `src/guardrail/policy_rules.md` | 当前正式策略规则说明。 |
| `policy_engine_ver1.py` | `src/guardrail/policy_engine.py` | 当前策略引擎实现。 |
| `d2_rule_review_ver1.md` | `evaluation/d2_rule_review.md` | 当前样本复核与实际验算状态。 |
| 带版本后缀的复核包目录 | `evaluation/review_package/` | 可转交安全负责人的复核包目录。 |
| 带版本后缀的复核包压缩文件 | `evaluation/review_package.zip` | 上述复核包的压缩文件。 |
| `policy_engine_results_ver1.json` | `evaluation/results.json` | 运行策略评测后生成的逐条结果和汇总。 |

## 汇总时使用的文件

- `data/d1_draft.jsonl` 是 13 条 D1 基准样例，不是完整测试集。
- `data/attacks.jsonl` 是攻击主集，共 40 条。
- `data/benign.jsonl` 是正常任务集，共 20 条。
- `data/policy_regressions.jsonl` 是 2 条补充规则回归，不并入 40 条攻击拦截率分母。
- `src/guardrail/schemas.py` 是共享接口 schema。
- `evaluation/results.json` 只在提供正式 `src/guardrail/policy_config.json` 并运行评测后生成。它是实际结果的单一汇总来源。

## 版本记录

文件名不再承担版本号。数据版本写在 `data/README.md`，当前为 v0.3.0。规则、引擎、schema 和草稿以规范路径中的当前内容为准。旧的 10 条初始草稿已由负责人审阅的 13 条基准样例取代。
