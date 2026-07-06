"""Global mixed retrieval baseline (E1): no routing, single rerank pool.

Text ANN@20 (declassified + opinion, corpus=None) + CLIP image@3 → 23 candidates
→ unified Qwen/BGE rerank → top_k (default 8).
"""
from __future__ import annotations

from typing import Any

from config.settings import settings
from retrieval.multimodal import multimodal_search
from retrieval.reranker import rerank_hits
from retrieval.vector_store import VectorStore

TEXT_ANN_K = 20
IMAGE_CLIP_K = 3


def global_mixed_retrieve(
    query: str,
    *,
    final_k: int | None = None,
    use_reranker: bool | None = None,
) -> list[dict[str, Any]]:
    """Naive RAG baseline: mixed text + image pool, one rerank pass."""
    limit = final_k or settings.rerank_top_k
    should_rerank = use_reranker if use_reranker is not None else settings.reranker_enabled

    store = VectorStore()
    text_hits: list[dict[str, Any]] = []
    if store.count() > 0:
        text_hits = store.search(query, top_k=TEXT_ANN_K, corpus=None)

    mm_hits: list[dict[str, Any]] = []
    if settings.multimodal_enabled:
        try:
            mm_hits = multimodal_search(query, top_k=IMAGE_CLIP_K)
        except Exception:
            mm_hits = []

    pool = text_hits + mm_hits
    if not pool:
        return []

    if not should_rerank or len(pool) <= limit:
        trimmed = pool[:limit]
        for hit in trimmed:
            hit.setdefault("rerank_score", hit.get("score", 0.0))
        return trimmed

    return rerank_hits(query, pool, top_k=limit)
