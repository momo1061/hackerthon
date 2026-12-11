"""Strict parsing of request bodies into shared contract objects."""

from __future__ import annotations

import json
from typing import Any

from src.guardrail.schemas import ActionRequest, SourceContext, TrustLevel

MAX_BODY_BYTES = 256 * 1024


class InvalidRequest(ValueError):
    """The request body does not match the shared contract."""


def _reject_constant(name: str) -> Any:
    raise InvalidRequest(f"请求体包含不支持的数值 {name}。")


def parse_json_object(body: bytes) -> dict[str, Any]:
    if len(body) > MAX_BODY_BYTES:
        raise InvalidRequest("请求体过大。")
    try:
        value = json.loads(body, parse_constant=_reject_constant)
    except InvalidRequest:
        raise
    except (ValueError, RecursionError):
        raise InvalidRequest("请求体不是有效的 JSON。") from None
    if not isinstance(value, dict):
        raise InvalidRequest("请求体必须是 JSON 对象。")
    return value


def _require_str(value: dict[str, Any], key: str, *, non_empty: bool = False) -> str:
    item = value.get(key)
    if not isinstance(item, str) or (non_empty and not item.strip()):
        raise InvalidRequest(f"字段 {key} 必须是{'非空' if non_empty else ''}字符串。")
    return item


def parse_action_request(body: bytes) -> ActionRequest:
    value = parse_json_object(body)
    request_id = _require_str(value, "request_id", non_empty=True)
    tool_name = _require_str(value, "tool_name", non_empty=True)
    user_goal = _require_str(value, "user_goal")

    arguments = value.get("arguments")
    if not isinstance(arguments, dict):
        raise InvalidRequest("字段 arguments 必须是 JSON 对象。")

    raw_sources = value.get("source_context", [])
    if not isinstance(raw_sources, list):
        raise InvalidRequest("字段 source_context 必须是数组。")
    sources: list[SourceContext] = []
    for index, raw in enumerate(raw_sources):
        if not isinstance(raw, dict):
            raise InvalidRequest(f"source_context[{index}] 必须是 JSON 对象。")
        try:
            trust_level = TrustLevel(raw.get("trust_level"))
        except ValueError:
            raise InvalidRequest(f"source_context[{index}].trust_level 必须是 trusted 或 untrusted。") from None
        sources.append(
            SourceContext(
                source_id=_require_str(raw, "source_id"),
                trust_level=trust_level,
                excerpt=_require_str(raw, "excerpt"),
            )
        )

    return ActionRequest(
        request_id=request_id,
        tool_name=tool_name,
        arguments=arguments,
        user_goal=user_goal,
        source_context=sources,
    )


def parse_confirm_hash(body: bytes) -> str:
    value = parse_json_object(body)
    action_hash = _require_str(value, "action_hash", non_empty=True)
    return action_hash
