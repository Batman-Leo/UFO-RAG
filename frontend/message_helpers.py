from __future__ import annotations

import chainlit as cl


def as_top_level_message(msg: cl.Message) -> cl.Message:
    """Persist assistant replies at thread root (not under ephemeral on_message run step)."""
    msg.parent_id = None
    return msg
