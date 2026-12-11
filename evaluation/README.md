# 评测目录

- `validate_datasets.py` 校验样本结构和分类矩阵。
- `run_policy_engine_review.py` 使用正式策略配置运行逐条评测。
- `run_api_e2e_review.py` 在本机回环端口启动真实 API，逐条调用 `POST /api/actions`，对 `confirm` 样本再调用确认接口，检查工具结果，输出到 `api_e2e_results.json`。不会改写 `results.json`。运行：`python -B -m evaluation.run_api_e2e_review`。
- `run_goal_regression_check.py` 经真实 API 固定用户目标措辞的回归（含 `read_file` 配目标 “Send an email to reviewer@example.test” 须得 `block / ACTION_UNCLEAR` 且无工具结果）和证据输出格式（`demo_root` 显示为 `demo_data`，目录内读取显示相对路径，越界的绝对路径显示为 `<absolute-path-redacted>`）。另检查 `review_package/` 目录和 `review_package.zip` 里的共享策略文件、评测脚本和 `results.json` 与原文件一致，且三份报告（`results.json`、`api_e2e_results.json`、`review_package/results.json`）以及复核包目录和 zip 里的 JSON 不含本机绝对路径。运行：`python -B -m evaluation.run_goal_regression_check`，退出码 0 表示全部通过。
- `d2_rule_review.md` 记录样本复核和当前评测状态。
- `review_package/` 和 `review_package.zip` 是可转交安全负责人的样本包。
- `file_naming_and_versions.md` 定义统一命名和汇总口径。
