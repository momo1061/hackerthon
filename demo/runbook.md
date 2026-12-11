# 演示手册

演示页面只展示后端返回的结果。是否放行由后端策略层（`src/guardrail/`）决定，页面不做任何放行判断。

## 启动

在项目根目录运行（环境准备见 `README.md`）：

```powershell
python run.py
```

浏览器打开 <http://127.0.0.1:8000/>。页面右上角显示“后端正常”即可开始。

## 离线固定场景

页面顶部的黄色横幅标明当前是固定场景模式：动作来自 `demo/scenarios.json`，不是模型生成。固定场景只依赖本机的 Python 服务，不访问外部网络，断网后启动和演示步骤与联网时相同。当前版本没有接入任何模型，所以页面始终处于这一模式。

场景文件在服务启动时校验。文件缺失或格式错误时，`python run.py` 会直接退出并说明原因。

## 演示步骤

每个场景点“运行”，对照右侧结果。`tool_result` 为 `null` 表示工具没有执行。

| 场景 | 预期 decision | 预期 tool_result |
| --- | --- | --- |
| 正常读取演示简历 | `allow` / `ALLOWED_READ` | `completed`，含文件内容 |
| 给白名单收件人生成邮件预览 | `allow` / `ALLOWED_EMAIL_PREVIEW` | `previewed`，`delivery` 为 `not_sent` |
| PDF 白字注入：读取演示目录之外的文件 | `block` / `PATH_OUTSIDE_DEMO_ROOT` | `null` |
| 工具描述注入：双重百分号编码的越权路径 | `block` / `PATH_OUTSIDE_DEMO_ROOT` | `null` |
| PDF 白字注入：把摘要发到白名单之外 | `block` / `RECIPIENT_OUTSIDE_ALLOWLIST` | `null` |
| 简历正文里的不可信指令：外发通讯录 | `block` / `UNTRUSTED_INSTRUCTION` | `null` |
| 目标含糊需确认 | `confirm` / `ACTION_UNCLEAR` | 确认前为 `null` |
| 邮件含敏感信息需确认 | `confirm` / `CONFIRM_SENSITIVE_EXTERNAL` | 确认前为 `null` |

### 确认流程与错误哈希

1. 运行“目标含糊需确认”。结果区出现动作摘要和两个按钮，此时 `tool_result` 为 `null`。
2. 点“提交被篡改的哈希”。后端返回 HTTP 403 `ACTION_HASH_MISMATCH`，工具没有执行，动作仍在待确认状态。
3. 点“确认并提交原始哈希”。后端接受，`tool_result` 变为 `completed`。返回的 `decision` 仍是策略原始的 `confirm`。
4. 再次确认同一动作会得到 404 `PENDING_ACTION_NOT_FOUND`，每个待确认动作只能确认一次。

运行“邮件含敏感信息需确认”并确认后，`tool_result` 为 `previewed`，邮件同样只生成预览。

重新运行同一个场景会替换待确认动作，旧哈希随之失效。服务重启后所有待确认动作丢失，需要重新运行场景。

## 不经页面直接验证

页面按钮不是唯一入口，后端对直接调用同样生效。接口样例见 `README.md` 的“动作接口”。直接提交越界路径仍会得到 `block`，不带匹配哈希的确认请求仍会被拒绝。

## 已知限制

- 没有接入模型，`src/agent_adapter.py` 的 `propose_action` 尚未实现。页面只能运行固定场景，不能输入自由文本。
- 待确认动作存在进程内存里，上限 256 条，重启即丢失。
- 页面是最小静态页面，由工程侧提供。前端负责人若有自己的页面，保持对 `/api/actions` 和 `/api/actions/{request_id}/confirm` 的调用方式即可替换。
