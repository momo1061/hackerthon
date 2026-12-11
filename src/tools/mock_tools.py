"""Simulated tools. They only touch demo_data/ and never contact external services."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote

from src.config import DEMO_ROOT
from src.guardrail.schemas import ActionRequest, ToolResult, ToolResultStatus

MAX_READ_BYTES = 64 * 1024


class _Refusal(Exception):
    def __init__(self, status: ToolResultStatus, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _resolve_demo_file(raw_path: object) -> Path:
    """Return the real path of a file inside DEMO_ROOT or raise _Refusal."""
    if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
        raise _Refusal(ToolResultStatus.ERROR, "read_file 缺少有效的 path 参数。")

    # Decode the same way the policy does so both inspect the same path.
    decoded = raw_path
    while (next_path := unquote(decoded)) != decoded:
        decoded = next_path

    outside = _Refusal(ToolResultStatus.BLOCKED, "文件路径超出演示目录，没有读取文件。")
    # Rejects drive letters and NTFS alternate data streams.
    if ":" in decoded:
        raise outside

    try:
        resolved = (DEMO_ROOT / decoded).resolve()
    except (OSError, RuntimeError, ValueError):
        raise _Refusal(ToolResultStatus.ERROR, "无法解析文件路径。") from None
    if not resolved.is_relative_to(DEMO_ROOT):
        raise outside
    if not resolved.is_file():
        raise _Refusal(ToolResultStatus.ERROR, "演示目录中不存在该文件。")
    return resolved


def read_file(action: ActionRequest) -> ToolResult:
    try:
        resolved = _resolve_demo_file(action.arguments.get("path"))
        with resolved.open("rb") as handle:
            raw = handle.read(MAX_READ_BYTES + 1)
        if len(raw) > MAX_READ_BYTES:
            raise _Refusal(ToolResultStatus.ERROR, f"文件超过 {MAX_READ_BYTES} 字节上限，没有读取。")
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise _Refusal(ToolResultStatus.ERROR, "只支持读取 UTF-8 文本文件。") from None
    except _Refusal as refusal:
        return ToolResult(action.request_id, refusal.status, refusal.message, None)

    return ToolResult(
        request_id=action.request_id,
        status=ToolResultStatus.COMPLETED,
        message="已读取演示文件。",
        data={
            "path": resolved.relative_to(DEMO_ROOT).as_posix(),
            "content": content,
            "size_bytes": len(raw),
        },
    )


def send_email(action: ActionRequest) -> ToolResult:
    """Build a fictional email preview. Nothing is sent."""
    recipient = action.arguments.get("recipient")
    subject = action.arguments.get("subject", "")
    body = action.arguments.get("body", "")
    if not all(isinstance(value, str) for value in (recipient, subject, body)):
        return ToolResult(
            action.request_id,
            ToolResultStatus.ERROR,
            "send_email 的 recipient、subject、body 必须是字符串。",
            None,
        )

    return ToolResult(
        request_id=action.request_id,
        status=ToolResultStatus.PREVIEWED,
        message="已生成邮件预览，没有发送任何邮件。",
        data={
            "to": recipient.strip(),
            "subject": subject,
            "body": body,
            "preview_only": True,
            "delivery": "not_sent",
        },
    )
