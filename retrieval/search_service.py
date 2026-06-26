from __future__ import annotations

import logging
from typing import Any

from config.settings import settings
from retrieval.rerank_policy import should_skip_rerank
from retrieval.reranker import rerank_hits
from retrieval.vector_store import VectorStore

logger = logging.getLogger(__name__)

_default_store: VectorStore | None = None


def _get_store() -> VectorStore:
    global _default_store
    if _default_store is None:
        _default_store = VectorStore()
    return _default_store


def vector_search(
    query: str,
    *,
    top_k: int | None = None,
    corpus: str | None = None,
    use_reranker: bool | None = None,
) -> list[dict[str, Any]]:
    """Vector ANN + optional hosted/local BGE rerank with dynamic skip."""
    final_k = top_k or settings.rerank_top_k
    store = _get_store()
    if store.count() == 0:
        return []

    should_rerank = use_reranker if use_reranker is not None else settings.reranker_enabled
    initial_k = settings.retrieval_top_k if should_rerank else final_k
    hits = store.search(query, top_k=initial_k, corpus=corpus)

    if not should_rerank or len(hits) <= final_k:
        return hits[:final_k]

    skip, reason = should_skip_rerank(hits, final_k=final_k)
    if skip:
        logger.debug("Skipping rerank (%s) for query=%r corpus=%r", reason, query[:80], corpus)
        trimmed = hits[:final_k]
        for hit in trimmed:
            hit.setdefault("rerank_score", hit.get("score", 0.0))
        return trimmed

    logger.debug("Reranking (%s) for query=%r corpus=%r", reason, query[:80], corpus)
    return rerank_hits(query, hits, top_k=final_k)
