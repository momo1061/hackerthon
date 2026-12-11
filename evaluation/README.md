# 评测目录

- `validate_datasets.py` 校验样本结构和分类矩阵。
- `run_policy_engine_review.py` 使用正式策略配置运行逐条评测。
- `run_api_e2e_review.py` 在本机回环端口启动真实 API，逐条调用 `POST /api/actions`，对 `confirm` 样本再调用确认接口，检查工具结果，输出到 `api_e2e_results.json`。不会改写 `results.json`。运行：`python -B -m evaluation.run_api_e2e_review`。
- `d2_rule_review.md` 记录样本复核和当前评测状态。
- `review_package/` 和 `review_package.zip` 是可转交安全负责人的样本包。
- `file_naming_and_versions.md` 定义统一命名和汇总口径。
