from __future__ import annotations

from frontend.message_helpers import as_top_level_message


class _FakeMessage:
    def __init__(self) -> None:
        self.parent_id = "ephemeral-run-step"


def test_as_top_level_message_clears_parent():
    msg = _FakeMessage()
    fixed = as_top_level_message(msg)  # type: ignore[arg-type]
    assert fixed.parent_id is None
