from __future__ import annotations

from agents.multimodal_constraints import (
    MultimodalConstraints,
    constraints_summary,
    is_short_followup,
)

_FOLLOWUP_MARKERS = (
    "刚才",
    "之前",
    "上面",
    "历史记录",
    "那个问题",
    "上一",
    "刚才问",
    "刚才的",
    "你刚才",
    "我刚刚",
)


def _last_user_turn(history: list[dict]) -> str | None:
    for turn in reversed(history):
        if turn.get("role") == "user" and (turn.get("content") or "").strip():
            return turn["content"].strip()
    return None


def _needs_followup_expansion(query: str, history: list[dict] | None) -> bool:
    if not history:
        return False
    lower = query.lower()
    if any(m in query or m in lower for m in _FOLLOWUP_MARKERS):
        return True
    return is_short_followup(query)


def rewrite_for_retrieval(
    query: str,
    history: list[dict] | None,
    *,
    constraints: MultimodalConstraints | None = None,
) -> str:
    """Expand follow-up queries with prior user question and active constraints."""
    parts = [query.strip()]

    if history and _needs_followup_expansion(query, history):
        prior = _last_user_turn(history)
        if prior and prior != query.strip():
            parts.append(f"（上下文：用户上一轮问题是：{prior}）")

    summary = constraints_summary(constraints)
    if summary:
        parts.append(f"（约束：{summary}）")

    if len(parts) == 1:
        return query
    return "\n\n".join(parts)
