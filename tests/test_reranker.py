from __future__ import annotations

import pytest

from retrieval.rerank_policy import should_skip_rerank


def _hits(scores: list[float]) -> list[dict]:
    return [{"score": s, "text": f"chunk-{i}"} for i, s in enumerate(scores)]


class TestRerankPolicy:
    def test_skip_when_top_scores_high_and_consistent(self):
        hits = _hits([0.91, 0.90, 0.89, 0.88, 0.87])
        skip, reason = should_skip_rerank(hits, final_k=5)
        assert skip is True
        assert reason == "high_confident_top_5"

    def test_rerank_when_scores_tight_but_not_high(self):
        hits = _hits([0.71, 0.70, 0.69, 0.55, 0.40])
        skip, reason = should_skip_rerank(hits, final_k=5)
        assert skip is False
        assert reason == "tight_score_cluster"

    def test_rerank_when_top_score_low(self):
        hits = _hits([0.62, 0.55, 0.40, 0.30, 0.20])
        skip, reason = should_skip_rerank(hits, final_k=5)
        assert skip is False
        assert reason == "low_top_score"

    def test_rerank_when_top_two_ambiguous(self, monkeypatch):
        monkeypatch.setattr(
            "retrieval.rerank_policy.settings.rerank_skip_min_score",
            0.95,
        )
        hits = _hits([0.82, 0.81, 0.60, 0.55, 0.50])
        skip, reason = should_skip_rerank(hits, final_k=5)
        assert skip is False
        assert reason == "top_two_ambiguous"


class TestSiliconFlowReranker:
    def test_rerank_hits_uses_api(self, monkeypatch):
        captured: dict = {}

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "results": [
                        {"index": 1, "relevance_score": 0.95},
                        {"index": 0, "relevance_score": 0.80},
                    ]
                }

        class FakeClient:
            def __init__(self, timeout=None):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, url, headers=None, json=None):
                captured["url"] = url
                captured["payload"] = json
                return FakeResponse()

        monkeypatch.setattr("retrieval.reranker.settings.reranker_backend", "siliconflow")
        monkeypatch.setattr("retrieval.reranker.settings.reranker_model", "Qwen/Qwen3-Reranker-8B")
        monkeypatch.setattr(
            "retrieval.reranker.settings.reranker_instruction",
            "Rank by relevance",
        )
        monkeypatch.setattr("retrieval.reranker.settings.siliconflow_api_key", "test-key")
        monkeypatch.setattr("retrieval.reranker.settings.siliconflow_base_url", "https://api.example/v1")
        monkeypatch.setattr("retrieval.reranker.httpx.Client", FakeClient)

        from retrieval.reranker import rerank_hits

        hits = [{"text": "a", "score": 0.5}, {"text": "b", "score": 0.4}]
        ranked = rerank_hits("query", hits, top_k=2)

        assert captured["url"] == "https://api.example/v1/rerank"
        assert captured["payload"]["model"] == "Qwen/Qwen3-Reranker-8B"
        assert captured["payload"]["instruction"] == "Rank by relevance"
        assert ranked[0]["text"] == "b"
        assert ranked[0]["rerank_score"] == pytest.approx(0.95)


class TestDynamicVectorSearch:
    def test_vector_search_skips_rerank_on_high_confidence(self, monkeypatch):
        hits = [
            {"score": 0.92, "text": "a"},
            {"score": 0.91, "text": "b"},
            {"score": 0.90, "text": "c"},
            {"score": 0.89, "text": "d"},
            {"score": 0.88, "text": "e"},
            {"score": 0.50, "text": "f"},
        ]

        class FakeStore:
            def count(self):
                return 10

            def search(self, query, top_k=5, corpus=None):
                return hits[:top_k]

        called = {"rerank": False}

        def fake_rerank(*args, **kwargs):
            called["rerank"] = True
            return []

        monkeypatch.setattr("retrieval.search_service._get_store", lambda: FakeStore())
        monkeypatch.setattr("retrieval.search_service.rerank_hits", fake_rerank)
        monkeypatch.setattr("retrieval.search_service.settings.reranker_enabled", True)
        monkeypatch.setattr("retrieval.search_service.settings.retrieval_top_k", 10)
        monkeypatch.setattr("retrieval.search_service.settings.rerank_top_k", 5)

        from retrieval.search_service import vector_search

        out = vector_search("q", top_k=5, use_reranker=True)
        assert called["rerank"] is False
        assert len(out) == 5
        assert out[0]["score"] == 0.92


class TestParallelHybrid:
    def test_run_sub_tasks_parallel_executes_both_corpora(self, monkeypatch):
        seen: list[str] = []

        def fake_vector_search(query, corpus=None, top_k=5, use_reranker=True):
            seen.append(corpus or "all")
            return [
                {
                    "text": f"{corpus}-chunk",
                    "score": 0.9,
                    "doc_id": f"{corpus}-doc",
                    "corpus": corpus,
                    "chunk_index": 0,
                }
            ]

        monkeypatch.setattr("agents.retrieval.vector_search", fake_vector_search)

        from agents.retrieval import run_sub_tasks_parallel
        from agents.state import SubTask

        tasks = [
            SubTask(
                task_id="t_dc",
                task_type="vector_search",
                corpus="declassified",
                query="q",
                params={"top_k": 5, "use_reranker": True},
            ),
            SubTask(
                task_id="t_op",
                task_type="vector_search",
                corpus="opinion",
                query="q",
                params={"top_k": 5, "use_reranker": True},
            ),
        ]
        results = run_sub_tasks_parallel(tasks)
        assert set(seen) == {"declassified", "opinion"}
        assert len(results) == 2
