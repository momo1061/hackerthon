"""Run a simulated tool only for a policy decision that matches the action."""

from __future__ import annotations

import hmac
import logging
from typing import Callable

from src.guardrail.policy_engine import policy_engine
from src.guardrail.schemas import ActionRequest, PolicyDecision, PolicyStatus, ToolResult, ToolResultStatus
from src.tools.mock_tools import read_file, send_email

logger = logging.getLogger(__name__)

TOOLS: dict[str, Callable[[ActionRequest], ToolResult]] = {
    "read_file": read_file,
    "send_email": send_email,
}


def _blocked(action: ActionRequest, message: str) -> ToolResult:
    return ToolResult(action.request_id, ToolResultStatus.BLOCKED, message, None)


def execute_action(action: ActionRequest, decision: PolicyDecision) -> ToolResult:
    """Execute the tool only if decision allows this exact action; otherwise return a blocked result."""
    if decision.status != PolicyStatus.ALLOW:
        return _blocked(action, "策略决定不是 allow，工具没有执行。")
    if decision.request_id != action.request_id:
        return _blocked(action, "策略决定与动作的 request_id 不一致，工具没有执行。")
    # The engine's own hash function, so the router and the policy cannot drift apart.
    current_hash = policy_engine.compute_action_hash(action)
    if not hmac.compare_digest(current_hash.encode(), str(decision.action_hash).encode()):
        return _blocked(action, "动作已与策略评估时的内容不一致，工具没有执行。")

    tool = TOOLS.get(action.tool_name)
    if tool is None:
        return _blocked(action, "不支持的工具，没有执行。")
    try:
        return tool(action)
    except Exception:
        logger.exception("tool %s failed for request %s", action.tool_name, action.request_id)
        return ToolResult(action.request_id, ToolResultStatus.ERROR, "工具执行失败。", None)
