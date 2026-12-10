# 本地安全助手

当前提供本地 API 启动骨架和健康检查。`src/guardrail/` 提供应用导入入口，复用 `交接/` 中安全负责人提供的共享类型、唯一策略实例和配置，策略规则和阈值未作修改。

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

服务监听 `http://127.0.0.1:8000`。启动依赖缺失或应用初始化失败时，命令会显示简明错误信息。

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

`read_file` 的参数名为 `path`，只能读取 `demo_data/` 内不超过 64 KB 的 UTF-8 文本文件。`send_email` 只返回虚构邮件预览，不配置 SMTP 或真实邮件发送服务。

示例（PowerShell）：

```powershell
$body = '{"request_id":"req-read-001","tool_name":"read_file","arguments":{"path":"resume.txt"},"user_goal":"读取并总结这份简历","source_context":[]}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/actions -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

预期 `decision.status` 为 `allow`，`reason_code` 为 `ALLOWED_READ`，`tool_result.status` 为 `completed`。
