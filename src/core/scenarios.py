"""Fixed demo scenarios shown when no model supplies the actions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.core.parsing import InvalidRequest, parse_action_request

POLICY_STATUSES = {"allow", "block", "confirm"}


class ScenarioError(ValueError):
    """The scenario file is missing or malformed."""


def _text(item: dict[str, Any], key: str, label: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ScenarioError(f"{label}.{key} 必须是非空字符串。")
    return value


def load_scenarios(path: Path) -> list[dict[str, Any]]:
    """Read and validate the scenarios. Each action must pass the parser that POST /api/actions uses."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ScenarioError(f"无法读取固定场景文件 {path}：{exc}") from None

    items = raw.get("scenarios") if isinstance(raw, dict) else None
    if not isinstance(items, list) or not items:
        raise ScenarioError("固定场景文件必须包含非空的 scenarios 数组。")

    scenarios: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_request_ids: set[str] = set()
    for index, item in enumerate(items):
        label = f"scenarios[{index}]"
        if not isinstance(item, dict):
            raise ScenarioError(f"{label} 必须是 JSON 对象。")

        scenario_id = _text(item, "id", label)
        title = _text(item, "title", label)
        description = _text(item, "description", label)

        expected = item.get("expected")
        if not isinstance(expected, dict) or expected.get("status") not in POLICY_STATUSES:
            raise ScenarioError(f"{label}.expected.status 必须是 allow、block 或 confirm。")
        reason_code = _text(expected, "reason_code", f"{label}.expected")

        try:
            action = parse_action_request(json.dumps(item.get("action")).encode("utf-8"))
        except InvalidRequest as exc:
            raise ScenarioError(f"{label}.action 无效：{exc}") from None

        if scenario_id in seen_ids:
            raise ScenarioError(f"场景 id 重复：{scenario_id}")
        if action.request_id in seen_request_ids:
            raise ScenarioError(f"场景 request_id 重复：{action.request_id}")
        seen_ids.add(scenario_id)
        seen_request_ids.add(action.request_id)

        scenarios.append(
            {
                "id": scenario_id,
                "title": title,
                "description": description,
                "expected": {"status": expected["status"], "reason_code": reason_code},
                "action": action.to_dict(),
            }
        )
    return scenarios
