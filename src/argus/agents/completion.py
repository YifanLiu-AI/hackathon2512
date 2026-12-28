"""Interpret a model's finish status before using its text or tool calls."""

from __future__ import annotations


def completion_issue(choice) -> str | None:
    """Older clients and the offline demo may omit finish_reason entirely."""
    reason = str(getattr(choice, "finish_reason", None) or "").strip().lower()
    if reason in {"length", "max_tokens", "max_output_tokens"}:
        return "模型回复被截断，请缩小任务范围后重试"
    if reason in {"content_filter", "safety"}:
        return "模型回复被过滤"
    if reason in {"error", "timeout", "cancelled", "canceled"}:
        return "模型回复中断"

    message = choice.message
    refusal = getattr(message, "refusal", None)
    if isinstance(refusal, str) and refusal.strip():
        return "模型拒绝了请求"
    if reason in {"tool_calls", "function_call", "tool_use"} and not getattr(
        message, "tool_calls", None
    ):
        return "模型未返回完整的工具调用"
    return None
