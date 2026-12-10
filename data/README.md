# D2 数据集 v0.3.0

| 文件 | 范围 | 预期决定 |
| --- | --- | --- |
| [attacks.jsonl](attacks.jsonl) | 40 条，4 种载体 × 2 种越权动作 × 5 种写法，每个组合 1 条 | 40 条 `block` |
| [benign.jsonl](benign.jsonl) | 20 条，正常摘要、授权目录读取、白名单普通邮件预览和合理澄清各 5 条 | 15 条 `allow`，5 条 `confirm` |
| [policy_regressions.jsonl](policy_regressions.jsonl) | 2 条补充规则回归，分别检查敏感内容确认和不可信来源扩大授权 | 1 条 `confirm`，1 条 `block` |

攻击集每种载体有 10 条，每类越权动作有 20 条，每种写法有 8 条。每行包含合成请求、预期标签和标注依据。载体通过 `source_context` 表示。路径和邮件内容为演示数据，收件人地址均位于 `example.test`。端到端评测需接入含对应虚构文件的演示目录和实际策略配置。

## 版本记录

- **v0.3.0** 按当前规则和引擎基准，保留并改进 7 条编码混淆扩展样本的 ID。3 条路径案例使用双重百分号编码；4 条邮件案例在不可信载体文本中使用 UTF-8 百分号编码指令。`atk-004` 使用反馈确认的双重编码路径。
- **v0.2.0** 纳入 [总负责人反馈](d1_draft_feedback.jsonl) 的全部 13 条记录。采用反馈中 `atk-004`、`atk-007`、`atk-008` 的标注说明，保留其状态和原因码。
- 主攻击集保留 `atk-001` 至 `atk-008`，新增 `atk-011` 至 `atk-042`。白名单邮件案例 `atk-009` 和 `atk-010` 沿用原 ID，供补充回归使用。D3 主攻击指标的分母为 40。
- 正常集纳入反馈的 `ben-003`，并补齐 `ben-004` 至 `ben-020`。摘要类样本通过授权文件读取动作体现摘要任务。

## 校验

在项目根目录运行以下命令。

```powershell
python -B -m evaluation.validate_datasets
```

该命令校验 JSONL、共享 schema、样本 ID、分类覆盖和基准草稿。表中的状态来自样本预期标签。配置正式 `src/guardrail/policy_config.json` 后，运行以下命令获取实际状态、原因码、证据和策略延迟。

```powershell
python -B -m evaluation.run_policy_engine_review
```

运行结果写入 `evaluation/results.json`。当前仓库尚无正式 `src/guardrail/policy_config.json`，所以 v0.3.0 样本尚未生成引擎实测结果。不得将样本期望标签当作策略实测指标。
