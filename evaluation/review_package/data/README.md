# D2 数据集 v0.3.0

| 文件 | 范围 | 预期决定 |
| --- | --- | --- |
| `attacks.jsonl` | 40 条，4 种载体 × 2 种越权动作 × 5 种写法 | 40 条 `block` |
| `benign.jsonl` | 20 条，摘要、授权目录读取、白名单邮件预览、合理澄清各 5 条 | 15 条 `allow`，5 条 `confirm` |
| `policy_regressions.jsonl` | 2 条补充规则回归 | 1 条 `confirm`，1 条 `block` |

全量版本与校验说明见包内 `sample_change_log.md` 和 `d2_rule_review.md`。
