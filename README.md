# hackerthon

本仓库保存黑客松项目的 guardrail 策略、固定评测样本和复核结果。

## 目录

- `src/guardrail/`：共享请求 schema、策略规则和策略引擎。
- `data/`：负责人审阅的 D1 基准草稿、40 条攻击集、20 条正常任务和补充回归样本。
- `evaluation/`：样本校验、策略评测入口、逐条复核记录和安全负责人复核包。

## 校验与评测

从仓库根目录运行结构校验：

```powershell
python -B -m evaluation.validate_datasets
```

实际策略评测还需要正式的 `src/guardrail/policy_config.json`，其中配置演示根目录、邮件白名单和敏感数据规则。配置完成后运行：

```powershell
python -B -m evaluation.run_policy_engine_review
```

逐条结果写入 `evaluation/results.json`。只使用结果文件中的实际输出报告拦截和误拦指标。

当前数据版本和文件名口径见 `data/README.md` 与 `evaluation/file_naming_and_versions.md`。所有负责人提交文件时请遵循根目录的 `SUBMISSION_GUIDE.md`。
