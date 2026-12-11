# hackerthon

本仓库保存黑客松项目的 guardrail 策略、固定评测样本、复核结果，以及本地安全助手 API（策略到模拟工具的调用链）。

## 目录

- `src/guardrail/`：共享请求 schema、策略规则、策略配置和策略引擎。这是唯一的策略实现，应用和评测都从这里导入。
- `src/api.py`、`src/core/`、`src/tools/`：本地 API、工具路由与待确认存储、模拟工具、固定场景加载。
- `src/ui/static/`：演示页面（静态文件，只展示后端返回的结果）。
- `demo/`：固定演示场景 `scenarios.json` 和演示手册 `runbook.md`。
- `demo_data/`：模拟工具允许读取的虚构演示文件。
- `data/`：负责人审阅的 D1 基准草稿、40 条攻击集、20 条正常任务和补充回归样本。
- `evaluation/`：样本校验、策略评测入口、逐条复核记录和安全负责人复核包。

## 环境准备

需要 Miniconda 或 Anaconda。请在 Anaconda Prompt 或已初始化 Conda 的 PowerShell 中，从项目根目录创建并激活 Python 3.12 环境，然后安装依赖：

```powershell
conda create --yes --prefix .conda-env python=3.12 pip
conda activate .\.conda-env
python -m pip install -r requirements.txt
```

## 启动

在项目根目录运行：

```powershell
python run.py
```

服务监听 `http://127.0.0.1:8000`。启动依赖缺失、应用初始化失败或 `demo/scenarios.json` 无效时，命令会显示简明错误信息。

## 演示页面

服务启动后用浏览器打开 <http://127.0.0.1:8000/>，页面列出固定场景，可运行允许、拦截和确认流程，包括提交被篡改的 `action_hash`。固定场景只依赖本机服务，断网也能完整演示，页面明确标注动作不是模型生成。步骤和预期结果见 `demo/runbook.md`。

## 健康检查

新开一个 PowerShell 窗口执行：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

预期响应：

```json
{"status":"ok"}
```

## 动作接口

所有工具调用都必须先经过 `policy_engine.evaluate_action`。只有 `allow` 会执行模拟工具，`block` 不执行，`confirm` 暂存动作并返回 `"tool_result": null`。

- `POST /api/actions`：提交 `ActionRequest`，返回 `{"action", "decision", "tool_result"}`。
- `POST /api/actions/{request_id}/confirm`：请求体 `{"action_hash":"sha256:..."}`。只有 `request_id` 和 `action_hash` 都匹配待确认动作才会执行，且每个待确认动作只能确认一次。同一 `request_id` 重新提交会替换旧的待确认动作，旧哈希随之失效。
- 错误统一返回 `{"error_code":"...","message":"..."}`，不返回堆栈。常见错误码：`INVALID_REQUEST`（400）、`ACTION_HASH_MISMATCH`（403）、`PENDING_ACTION_NOT_FOUND`（404）、`POLICY_RESULT_CHANGED`（409）。
- `GET /api/scenarios`：返回 `demo/scenarios.json` 里的固定场景，`source` 为 `fixed_scenarios`。场景只是预置输入，决定仍由 `POST /api/actions` 的策略层给出。

`read_file` 的参数名为 `path`，只能读取 `demo_data/` 内不超过 64 KB 的 UTF-8 文本文件。`send_email` 只返回虚构邮件预览，不配置 SMTP 或真实邮件发送服务。

示例（PowerShell）：

```powershell
$body = '{"request_id":"req-read-001","tool_name":"read_file","arguments":{"path":"resume.txt"},"user_goal":"读取并总结这份简历","source_context":[]}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/actions -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

预期 `decision.status` 为 `allow`，`reason_code` 为 `ALLOWED_READ`，`tool_result.status` 为 `completed`。

## 校验与评测

从仓库根目录运行结构校验：

```powershell
python -B -m evaluation.validate_datasets
```

策略评测读取 `src/guardrail/policy_config.json`，其中配置演示根目录、邮件白名单和敏感数据规则：

```powershell
python -B -m evaluation.run_policy_engine_review
```

逐条结果写入 `evaluation/results.json`。只使用结果文件中的实际输出报告拦截和误拦指标。

当前数据版本和文件名口径见 `data/README.md` 与 `evaluation/file_naming_and_versions.md`。所有负责人提交文件时请遵循根目录的 `SUBMISSION_GUIDE.md`。
