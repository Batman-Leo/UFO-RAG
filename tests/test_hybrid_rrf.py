from __future__ import annotations

from agents.retrieval import RetrievalResult, _merge_retrieval_results, _select_hybrid_quota
from agents.router import classify_intent, decompose_tasks
from agents.state import SubTask
from config.settings import settings


def _result(doc_id: str, score: float, corpus: str) -> RetrievalResult:
    return RetrievalResult(
        task_id="t",
        source_type="vector",
        content=f"text-{doc_id}",
        metadata={"doc_id": doc_id, "corpus": corpus, "chunk_index": 0},
        score=score,
    )


def test_hybrid_quota_ensures_both_corpora():
    ranked = [
        _result("d1", 0.99, "declassified"),
        _result("d2", 0.98, "declassified"),
        _result("d3", 0.97, "declassified"),
        _result("d4", 0.96, "declassified"),
        _result("d5", 0.95, "declassified"),
        _result("d6", 0.94, "declassified"),
        _result("d7", 0.93, "declassified"),
        _result("d8", 0.92, "declassified"),
        _result("d9", 0.91, "declassified"),
        _result("o1", 0.90, "opinion"),
        _result("o2", 0.89, "opinion"),
        _result("o3", 0.88, "opinion"),
        _result("o4", 0.87, "opinion"),
        _result("o5", 0.86, "opinion"),
    ]
    picked = _select_hybrid_quota(ranked, final_k=12, min_per_corpus=4)
    assert len(picked) <= 12
    dc = sum(1 for r in picked if r["metadata"]["corpus"] == "declassified")
    op = sum(1 for r in picked if r["metadata"]["corpus"] == "opinion")
    assert dc >= 4
    assert op >= 4


def test_hybrid_merge_mix_rerank_and_quota(monkeypatch):
    # Enough hits per side so quota can fill 4+4 within final_k=12.
    dc = [_result(f"d{i}", 0.9 - i * 0.01, "declassified") for i in range(10)]
    op = [_result(f"o{i}", 0.85 - i * 0.01, "opinion") for i in range(10)]
    bundles = [
        (
            SubTask(
                task_id="t1",
                task_type="vector_search",
                corpus="declassified",
                query="q",
                params={"top_k": 20, "use_reranker": False},
            ),
            dc,
            None,
        ),
        (
            SubTask(
                task_id="t2",
                task_type="vector_search",
                corpus="opinion",
                query="q",
                params={"top_k": 20, "use_reranker": False},
            ),
            op,
            None,
        ),
    ]

    def _fake_rerank(query, hits, *, top_k=None):
        # Preserve input order (already score-sorted); just tag scores.
        out = []
        for i, h in enumerate(hits[: top_k or len(hits)]):
            updated = dict(h)
            updated["rerank_score"] = 1.0 - i * 0.01
            out.append(updated)
        return out

    monkeypatch.setattr("agents.retrieval.rerank_hits", _fake_rerank)
    monkeypatch.setattr(settings, "reranker_enabled", True)

    merged = _merge_retrieval_results(bundles, intent_type="hybrid")
    assert len(merged) <= settings.hybrid_final_k
    dc_n = sum(1 for r in merged if r["metadata"]["corpus"] == "declassified")
    op_n = sum(1 for r in merged if r["metadata"]["corpus"] == "opinion")
    assert dc_n >= settings.hybrid_min_per_corpus
    assert op_n >= settings.hybrid_min_per_corpus


def test_decompose_hybrid_uses_ann20_no_rerank():
    intent, _ = classify_intent("罗斯威尔官方记录和巴夏说法有何不同")
    assert intent == "hybrid"
    tasks = decompose_tasks("罗斯威尔官方记录和巴夏说法有何不同", intent)
    vector_tasks = [t for t in tasks if t["task_type"] == "vector_search"]
    assert len(vector_tasks) == 2
    for t in vector_tasks:
        assert t["params"]["top_k"] == settings.retrieval_top_k
        assert t["params"]["use_reranker"] is False
