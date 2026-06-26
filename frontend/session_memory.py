from __future__ import annotations

from typing import Any

from agents.multimodal_constraints import (
    MultimodalConstraints,
    merge_constraints,
    parse_multimodal_constraints,
)

SESSION_KEY_CHAT_HISTORY = "chat_history"
SESSION_KEY_MM_CONSTRAINTS = "multimodal_constraints"
MAX_HISTORY_TURNS = 20


def history_from_thread(thread: dict[str, Any]) -> list[dict[str, str]]:
    """Rebuild chat_history from Chainlit thread steps."""
    history: list[dict[str, str]] = []
    for step in thread.get("steps") or []:
        step_type = step.get("type") or ""
        output = (step.get("output") or "").strip()
        if not output:
            continue
        if step_type == "user_message":
            history.append({"role": "user", "content": output})
        elif step_type == "assistant_message":
            history.append({"role": "assistant", "content": output})
    return history[-MAX_HISTORY_TURNS:]


def constraints_from_history(history: list[dict] | None) -> MultimodalConstraints:
    merged = MultimodalConstraints()
    if not history:
        return merged
    for turn in history:
        if turn.get("role") != "user":
            continue
        content = (turn.get("content") or "").strip()
        if content:
            merged = merge_constraints(merged, parse_multimodal_constraints(content, None))
    return merged


def init_session_defaults() -> dict[str, Any]:
    return {
        SESSION_KEY_CHAT_HISTORY: [],
        SESSION_KEY_MM_CONSTRAINTS: MultimodalConstraints().to_dict(),
    }
