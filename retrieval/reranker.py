from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

import httpx

from config.settings import settings

logger = logging.getLogger(__name__)

_QWEN_RERANKER_PREFIX = "Qwen/Qwen3-Reranker"


@lru_cache(maxsize=1)
def get_reranker():
    """Local CrossEncoder — only when RERANKER_BACKEND=local or API fallback."""
    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        settings.reranker_local_model,
        device=settings.embedding_device,
    )


def _apply_ranked_scores(
    hits: list[dict[str, Any]],
    ranked: list[tuple[int, float]],
    *,
    top_k: int,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for index, score in ranked[:top_k]:
        updated = dict(hits[index])
        updated["rerank_score"] = float(score)
        results.append(updated)
    return results


def _rerank_local(
    query: str,
    hits: list[dict[str, Any]],
    *,
    top_k: int,
) -> list[dict[str, Any]]:
    pairs = [(query, hit.get("text", "")) for hit in hits]
    model = get_reranker()
    scores = model.predict(pairs)
    ranked = sorted(
        enumerate(scores),
        key=lambda item: float(item[1]),
        reverse=True,
    )
    return _apply_ranked_scores(
        hits,
        [(idx, float(score)) for idx, score in ranked],
        top_k=top_k,
    )


def _siliconflow_headers() -> dict[str, str]:
    api_key = settings.siliconflow_api_key
    if not api_key:
        raise RuntimeError(
            "SILICONFLOW_API_KEY is required when RERANKER_BACKEND=siliconflow"
        )
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def _siliconflow_rerank_url() -> str:
    base = settings.siliconflow_base_url.rstrip("/")
    path = settings.siliconflow_rerank_path
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}"


def _siliconflow_payload(
    query: str,
    documents: list[str],
    *,
    top_k: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": settings.reranker_model,
        "query": query,
        "documents": documents,
        "top_n": top_k,
        "return_documents": False,
    }
    if settings.reranker_model.startswith(_QWEN_RERANKER_PREFIX):
        instruction = (settings.reranker_instruction or "").strip()
        if instruction:
            payload["instruction"] = instruction
    return payload


def _rerank_siliconflow(
    query: str,
    hits: list[dict[str, Any]],
    *,
    top_k: int,
) -> list[dict[str, Any]]:
    documents = [hit.get("text", "") for hit in hits]
    payload = _siliconflow_payload(query, documents, top_k=top_k)
    url = _siliconflow_rerank_url()
    timeout = httpx.Timeout(settings.reranker_api_timeout_sec)
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=_siliconflow_headers(), json=payload)
        response.raise_for_status()
        data = response.json()

    ranked: list[tuple[int, float]] = []
    for item in data.get("results", []):
        index = int(item["index"])
        score = float(item.get("relevance_score", item.get("score", 0.0)))
        ranked.append((index, score))
    ranked.sort(key=lambda pair: pair[1], reverse=True)
    return _apply_ranked_scores(hits, ranked, top_k=top_k)


def _effective_backend() -> str:
    backend = settings.reranker_backend.lower()
    if backend == "siliconflow" and not settings.siliconflow_api_key:
        logger.warning(
            "RERANKER_BACKEND=siliconflow but SILICONFLOW_API_KEY is empty; using local reranker"
        )
        return "local"
    return backend


def rerank_hits(
    query: str,
    hits: list[dict[str, Any]],
    *,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    if not hits:
        return []
    limit = top_k or settings.rerank_top_k
    backend = _effective_backend()
    if backend == "siliconflow":
        try:
            return _rerank_siliconflow(query, hits, top_k=limit)
        except Exception as exc:
            if not settings.reranker_local_fallback:
                raise
            logger.warning("SiliconFlow rerank failed, falling back to local: %s", exc)
            return _rerank_local(query, hits, top_k=limit)
    return _rerank_local(query, hits, top_k=limit)


def warmup_reranker() -> None:
    """Preload local reranker weights; no-op for hosted backend."""
    if _effective_backend() != "local":
        return
    if settings.reranker_enabled:
        get_reranker()
