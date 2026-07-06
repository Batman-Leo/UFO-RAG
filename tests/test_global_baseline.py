from __future__ import annotations

from eval.experiments import get_experiment


def test_e1_is_global_baseline():
    spec = get_experiment("E1")
    assert spec.global_baseline is True
    assert spec.reranker is True
    assert spec.top_k == 8


def test_global_mixed_retrieve_merges_and_reranks(monkeypatch):
    from retrieval import global_baseline as gb

    def fake_search(self, query, top_k=20, corpus=None):
        assert corpus is None
        return [{"text": f"t{i}", "score": 0.5, "doc_id": f"d{i}", "corpus": "declassified"} for i in range(top_k)]

    def fake_mm(query, top_k=3):
        return [{"text": "img", "score": 0.4, "doc_id": "img1", "corpus": "multimodal"} for _ in range(top_k)]

    def fake_rerank(query, hits, top_k=8):
        return hits[:top_k]

    monkeypatch.setattr(gb.VectorStore, "count", lambda self: 100)
    monkeypatch.setattr(gb.VectorStore, "search", fake_search)
    monkeypatch.setattr(gb, "multimodal_search", fake_mm)
    monkeypatch.setattr(gb, "rerank_hits", fake_rerank)
    monkeypatch.setattr(gb.settings, "multimodal_enabled", True)
    monkeypatch.setattr(gb.settings, "reranker_enabled", True)

    out = gb.global_mixed_retrieve("test query", final_k=8)
    assert len(out) == 8
