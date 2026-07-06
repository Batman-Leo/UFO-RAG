from __future__ import annotations

from agents.graph import run_agent_pipeline


def test_skip_query_rewrite_when_no_history(monkeypatch):
    captured: dict = {}

    def fake_rewrite(query, history, *, constraints=None):
        captured["rewritten"] = True
        return query + " rewritten"

    def fake_invoke(self, state):
        captured["retrieval_query"] = state.get("retrieval_query")
        return {**state, "hits": [], "retrieval_results": [], "intent_type": "fact_check"}

    monkeypatch.setattr("agents.graph.rewrite_for_retrieval", fake_rewrite)
    monkeypatch.setattr("agents.graph.get_graph", lambda: type("G", (), {"invoke": fake_invoke})())

    run_agent_pipeline("罗斯威尔官方怎么说？", chat_history=[], skip_query_rewrite=True)
    assert captured.get("rewritten") is None
    assert captured["retrieval_query"] == "罗斯威尔官方怎么说？"
