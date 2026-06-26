from __future__ import annotations

from frontend.session_memory import history_from_thread
from rag.query_rewrite import rewrite_for_retrieval


def test_history_from_thread():
    thread = {
        "steps": [
            {"type": "user_message", "output": "有没有雪茄形照片"},
            {"type": "assistant_message", "output": "未找到匹配图片。"},
            {"type": "run", "output": "ignored"},
            {"type": "user_message", "output": "那椭球形的呢"},
        ]
    }
    history = history_from_thread(thread)
    assert len(history) == 3
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"
    assert history[2]["content"] == "那椭球形的呢"


def test_rewrite_short_followup():
    history = [{"role": "user", "content": "有没有雪茄形官方照片"}]
    rewritten = rewrite_for_retrieval("那椭球形的呢", history)
    assert "上下文" in rewritten
    assert "雪茄形" in rewritten
