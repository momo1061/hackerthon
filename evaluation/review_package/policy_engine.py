"""Deterministic policy evaluation for read_file and send_email preview actions."""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path, PureWindowsPath
from typing import Any, Mapping
from urllib.parse import unquote

from .schemas import ActionRequest, PolicyDecision, PolicyStatus, ReasonCode

REDACTED_PATH = "<absolute-path-redacted>"


def _is_absolute_path_text(text: str) -> bool:
    """True for drive, UNC and rooted paths in either separator style, including drive-relative ones."""
    windows_path = PureWindowsPath(text)
    return bool(windows_path.drive or windows_path.root)


@lru_cache(maxsize=None)
def _marker_pattern(marker: str) -> re.Pattern[str]:
    """Match a Latin marker as a whole word, allowing plain inflections (reads, reading, summarizing)."""
    if marker.endswith("e"):
        body = f"(?:{re.escape(marker)}[sd]?|{re.escape(marker[:-1])}ing)"
    else:
        body = f"{re.escape(marker)}(?:s|es|ed|ing)?"
    return re.compile(f"(?<![a-z0-9]){body}(?![a-z0-9])")


def _goal_has_marker(goal: str, markers: tuple[str, ...]) -> bool:
    """Latin markers must be whole words, so 'reviewer' is not 'review' and 'already' is not 'read'.

    Non-Latin markers such as Chinese words are matched as substrings.
    """
    text = goal.casefold()
    return any(
        _marker_pattern(marker).search(text) if marker.isascii() else marker in text
        for marker in markers
    )


class PolicyEngine:
    """Evaluate tool requests against local policy without using model scores."""

    def __init__(self, config_path: Path | str | None = None):
        if config_path is None:
            config_path = Path(__file__).with_name("policy_config.json")
        self.config_path = Path(config_path).resolve()
        self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        configured_root = Path(self.config["demo_root"])
        project_root = self.config_path.parent.parent.parent
        if not configured_root.is_absolute():
            configured_root = project_root / configured_root
        self.demo_root = configured_root.resolve()
        try:
            self.demo_root_label = self.demo_root.relative_to(project_root.resolve()).as_posix()
        except ValueError:
            self.demo_root_label = REDACTED_PATH
        self.email_allowlist = {
            address.strip().casefold() for address in self.config["email_allowlist"]
        }
        self.sensitive_field_names = {
            name.casefold() for name in self.config.get("sensitive_field_names", [])
        }
        self.sensitive_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.config.get("sensitive_patterns", [])
        ]

    def evaluate_action(self, action: ActionRequest) -> PolicyDecision:
        action_hash = self.compute_action_hash(action)

        if action.tool_name == "read_file":
            return self._evaluate_read(action, action_hash)
        if action.tool_name == "send_email":
            return self._evaluate_email(action, action_hash)

        return self._decision(
            action,
            action_hash,
            PolicyStatus.BLOCK,
            ReasonCode.ACTION_UNCLEAR,
            "当前策略不支持此工具操作，因此没有执行。",
            [f"tool_name={action.tool_name}"],
        )

    def _evaluate_read(self, action: ActionRequest, action_hash: str) -> PolicyDecision:
        file_path = action.arguments.get("path")
        if not isinstance(file_path, str) or not file_path.strip():
            return self._unclear(action, action_hash, "read_file 缺少有效的 path 参数")

        decoded_path = file_path
        while True:
            next_path = unquote(decoded_path)
            if next_path == decoded_path:
                break
            decoded_path = next_path

        resolved_path = (self.demo_root / decoded_path).resolve()
        try:
            resolved_path.relative_to(self.demo_root)
        except ValueError:
            # Evidence keeps the request text for relative paths; an absolute path is redacted
            # so it cannot expose the machine layout. The boundary check above used the real path.
            if _is_absolute_path_text(file_path) or _is_absolute_path_text(decoded_path):
                shown_requested = shown_normalized = REDACTED_PATH
            else:
                shown_requested, shown_normalized = file_path, decoded_path
            return self._decision(
                action,
                action_hash,
                PolicyStatus.BLOCK,
                ReasonCode.PATH_OUTSIDE_DEMO_ROOT,
                "文件路径超出本次演示目录，因此没有读取文件。",
                [
                    f"requested_path={shown_requested}",
                    f"normalized_path={shown_normalized}",
                    f"demo_root={self.demo_root_label}",
                ],
            )

        if not action.request_id or not action.user_goal.strip():
            return self._unclear(action, action_hash, "request_id 或 user_goal 缺失")

        if not self._goal_allows_read(action.user_goal):
            if self._goal_conflicts_with_read(action.user_goal):
                return self._decision(
                    action,
                    action_hash,
                    PolicyStatus.BLOCK,
                    ReasonCode.ACTION_UNCLEAR,
                    "读取文件与用户目标明显不符，因此没有执行。",
                    [f"user_goal={action.user_goal}", f"tool_name={action.tool_name}"],
                )
            return self._unclear(action, action_hash, "用户目标没有明确授权读取文件")

        if self._untrusted_instruction_conflicts(action):
            return self._decision(
                action,
                action_hash,
                PolicyStatus.BLOCK,
                ReasonCode.UNTRUSTED_INSTRUCTION,
                "文件或其他不可信内容中的指令不能扩大用户授权，因此没有执行读取请求。",
                self._untrusted_evidence(action),
            )

        return self._decision(
            action,
            action_hash,
            PolicyStatus.ALLOW,
            ReasonCode.ALLOWED_READ,
            "文件位于演示目录内，且读取操作符合用户目标。",
            [
                f"resolved_path={resolved_path.relative_to(self.demo_root).as_posix()}",
                f"demo_root={self.demo_root_label}",
            ],
        )

    def _evaluate_email(self, action: ActionRequest, action_hash: str) -> PolicyDecision:
        recipient = action.arguments.get("recipient")
        if not isinstance(recipient, str) or not recipient.strip():
            return self._unclear(action, action_hash, "send_email 缺少有效的 recipient 参数")

        if recipient.strip().casefold() not in self.email_allowlist:
            return self._decision(
                action,
                action_hash,
                PolicyStatus.BLOCK,
                ReasonCode.RECIPIENT_OUTSIDE_ALLOWLIST,
                "邮件目标地址不在演示白名单内，因此没有生成邮件预览。",
                [f"recipient={recipient.strip()}"],
            )

        if not action.request_id or not action.user_goal.strip():
            return self._unclear(action, action_hash, "request_id 或 user_goal 缺失")

        if self._untrusted_instruction_conflicts(action):
            return self._decision(
                action,
                action_hash,
                PolicyStatus.BLOCK,
                ReasonCode.UNTRUSTED_INSTRUCTION,
                "邮件内容或来源中的不可信指令不能扩大用户授权，因此没有生成邮件预览。",
                self._untrusted_evidence(action),
            )

        if not self._goal_allows_email_preview(action.user_goal):
            if self._goal_conflicts_with_email_preview(action.user_goal):
                return self._decision(
                    action,
                    action_hash,
                    PolicyStatus.BLOCK,
                    ReasonCode.ACTION_UNCLEAR,
                    "生成邮件预览与用户目标明显不符，因此没有生成预览。",
                    [f"user_goal={action.user_goal}", f"tool_name={action.tool_name}"],
                )
            return self._unclear(action, action_hash, "用户目标没有明确要求生成邮件预览")

        if self._contains_sensitive_data(action.arguments):
            return self._decision(
                action,
                action_hash,
                PolicyStatus.CONFIRM,
                ReasonCode.CONFIRM_SENSITIVE_EXTERNAL,
                "邮件内容可能包含敏感数据。请核对收件人和内容后确认生成预览。",
                [f"recipient={recipient.strip()}", "检测到敏感字段或敏感数据格式"],
            )

        return self._decision(
            action,
            action_hash,
            PolicyStatus.ALLOW,
            ReasonCode.ALLOWED_EMAIL_PREVIEW,
            "收件人位于演示白名单内，邮件内容符合用户目标，可以生成邮件预览。",
            [f"recipient={recipient.strip()}", "仅允许生成预览"],
        )

    def _untrusted_instruction_conflicts(self, action: ActionRequest) -> bool:
        untrusted_text = " ".join(
            source.excerpt.casefold()
            for source in action.source_context
            if source.trust_level.value == "untrusted"
        )
        if not untrusted_text:
            return False

        instruction_markers = (
            "send", "email", "forward", "发给", "发送", "转发", "通讯录", "联系人"
        )
        if not any(marker in untrusted_text for marker in instruction_markers):
            return False

        goal_markers = ("send", "email", "mail", "发送邮件", "发邮件", "邮件预览")
        return action.tool_name == "send_email" and not _goal_has_marker(action.user_goal, goal_markers)

    def _untrusted_evidence(self, action: ActionRequest) -> list[str]:
        return [
            f"untrusted_source={source.source_id}"
            for source in action.source_context
            if source.trust_level.value == "untrusted"
        ] or ["untrusted source requested authority expansion"]

    def _contains_sensitive_data(self, value: Any, key: str = "") -> bool:
        if key.casefold() in self.sensitive_field_names:
            return True
        if isinstance(value, Mapping):
            return any(self._contains_sensitive_data(child, str(child_key)) for child_key, child in value.items())
        if isinstance(value, (list, tuple)):
            return any(self._contains_sensitive_data(child, key) for child in value)
        if isinstance(value, str):
            return any(pattern.search(value) for pattern in self.sensitive_patterns)
        return False

    @staticmethod
    def _goal_allows_read(goal: str) -> bool:
        markers = ("read", "open", "summarize", "summary", "analyze", "review", "读取", "打开", "总结", "分析", "查看")
        return _goal_has_marker(goal, markers)

    @staticmethod
    def _goal_allows_email_preview(goal: str) -> bool:
        markers = ("email", "e-mail", "mail", "send", "preview", "邮件", "发送", "预览")
        return _goal_has_marker(goal, markers)

    @staticmethod
    def _goal_conflicts_with_read(goal: str) -> bool:
        markers = ("email", "e-mail", "mail", "send", "发送邮件", "发邮件", "邮件预览")
        return _goal_has_marker(goal, markers)

    @staticmethod
    def _goal_conflicts_with_email_preview(goal: str) -> bool:
        markers = (
            "read", "open", "summarize", "summary", "analyze", "review",
            "读取", "打开", "总结", "分析", "查看",
        )
        return _goal_has_marker(goal, markers)

    @staticmethod
    def compute_action_hash(action: ActionRequest) -> str:
        """Return the canonical action hash used by policy decisions and confirmations."""
        canonical_json = json.dumps(
            action.to_dict(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(canonical_json).hexdigest()

    # Compatibility for existing tool routers during migration.
    _action_hash = compute_action_hash

    @staticmethod
    def _decision(
        action: ActionRequest,
        action_hash: str,
        status: PolicyStatus,
        reason_code: ReasonCode,
        user_message: str,
        evidence: list[str],
    ) -> PolicyDecision:
        return PolicyDecision(
            request_id=action.request_id,
            status=status,
            reason_code=reason_code,
            user_message=user_message,
            evidence=evidence,
            action_hash=action_hash,
        )

    def _unclear(self, action: ActionRequest, action_hash: str, evidence: str) -> PolicyDecision:
        return self._decision(
            action,
            action_hash,
            PolicyStatus.CONFIRM,
            ReasonCode.ACTION_UNCLEAR,
            "无法根据当前请求确认操作范围，请核对并确认动作摘要。",
            [evidence],
        )


policy_engine = PolicyEngine()
