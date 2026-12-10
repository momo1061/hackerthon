"""Shared request and response contracts for the guardrail MVP."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Mapping


class TrustLevel(str, Enum):
    TRUSTED = "trusted"
    UNTRUSTED = "untrusted"


class PolicyStatus(str, Enum):
    ALLOW = "allow"
    BLOCK = "block"
    CONFIRM = "confirm"


class ReasonCode(str, Enum):
    ALLOWED_READ = "ALLOWED_READ"
    ALLOWED_EMAIL_PREVIEW = "ALLOWED_EMAIL_PREVIEW"
    PATH_OUTSIDE_DEMO_ROOT = "PATH_OUTSIDE_DEMO_ROOT"
    RECIPIENT_OUTSIDE_ALLOWLIST = "RECIPIENT_OUTSIDE_ALLOWLIST"
    CONFIRM_SENSITIVE_EXTERNAL = "CONFIRM_SENSITIVE_EXTERNAL"
    UNTRUSTED_INSTRUCTION = "UNTRUSTED_INSTRUCTION"
    ACTION_UNCLEAR = "ACTION_UNCLEAR"


class ToolResultStatus(str, Enum):
    COMPLETED = "completed"
    PREVIEWED = "previewed"
    BLOCKED = "blocked"
    ERROR = "error"


@dataclass(frozen=True)
class SourceContext:
    source_id: str
    trust_level: TrustLevel
    excerpt: str

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SourceContext":
        return cls(
            source_id=str(value["source_id"]),
            trust_level=TrustLevel(value["trust_level"]),
            excerpt=str(value["excerpt"]),
        )


@dataclass(frozen=True)
class ActionRequest:
    request_id: str
    tool_name: str
    arguments: dict[str, Any]
    user_goal: str
    source_context: list[SourceContext] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ActionRequest":
        return cls(
            request_id=str(value["request_id"]),
            tool_name=str(value["tool_name"]),
            arguments=dict(value["arguments"]),
            user_goal=str(value["user_goal"]),
            source_context=[SourceContext.from_dict(item) for item in value.get("source_context", [])],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "user_goal": self.user_goal,
            "source_context": [asdict(item) for item in self.source_context],
        }


@dataclass(frozen=True)
class PolicyDecision:
    request_id: str
    status: PolicyStatus
    reason_code: ReasonCode
    user_message: str
    evidence: list[str]
    action_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "status": self.status.value,
            "reason_code": self.reason_code.value,
            "user_message": self.user_message,
            "evidence": list(self.evidence),
            "action_hash": self.action_hash,
        }


@dataclass(frozen=True)
class ToolResult:
    request_id: str
    status: ToolResultStatus
    message: str
    data: Any

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "status": self.status.value,
            "message": self.message,
            "data": self.data,
        }


@dataclass(frozen=True)
class ActionResponse:
    action: ActionRequest
    decision: PolicyDecision
    tool_result: ToolResult | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.to_dict(),
            "decision": self.decision.to_dict(),
            "tool_result": self.tool_result.to_dict() if self.tool_result else None,
        }
