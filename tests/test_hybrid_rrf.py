from __future__ import annotations

from agents.retrieval import RetrievalResult, _merge_retrieval_results
from agents.state import SubTask


def _result(doc_id: str, score: float) -> RetrievalResult:
    return RetrievalResult(
        task_id="t",
        source_type="vector",
        content=f"text-{doc_id}",
        metadata={"doc_id": doc_id},
        score=score,
    )


def test_hybrid_merge_uses_rrf_and_caps():
    dc = [_result("a", 0.9), _result("b", 0.8), _result("c", 0.7)]
    op = [_result("b", 0.95), _result("d", 0.6), _result("e", 0.5)]
    bundles = [
        (
            SubTask(task_id="t1", task_type="vector_search", corpus="declassified", query="q", params={}),
            dc,
            None,
        ),
        (
            SubTask(task_id="t2", task_type="vector_search", corpus="opinion", query="q", params={}),
            op,
            None,
        ),
    ]
    merged = _merge_retrieval_results(bundles, intent_type="hybrid")
    assert len(merged) <= 8
    doc_ids = [r["metadata"]["doc_id"] for r in merged]
    assert "b" in doc_ids
