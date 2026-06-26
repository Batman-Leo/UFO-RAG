from __future__ import annotations

import re
from typing import Any

from eval.schemas import EvalRecord


def citation_accuracy(item: EvalRecord, hits: list[dict[str, Any]]) -> float:
    """Fraction of relevant_doc_ids found in retrieved hits (0-1)."""
    expected = set(item.get("relevant_doc_ids") or [])
    if not expected:
        return 1.0
    retrieved = {str(h.get("doc_id") or "") for h in hits if h.get("doc_id")}
    if not retrieved:
        return 0.0
    return len(expected & retrieved) / len(expected)


def lexical_overlap(answer: str, ground_truth: str) -> float:
    """Simple token overlap F1 proxy when Ragas unavailable."""
    def tokens(s: str) -> set[str]:
        return set(re.findall(r"[\w\u4e00-\u9fff]+", s.lower()))

    a, g = tokens(answer), tokens(ground_truth)
    if not a or not g:
        return 0.0
    inter = len(a & g)
    prec = inter / len(a)
    rec = inter / len(g)
    if prec + rec == 0:
        return 0.0
    return 2 * prec * rec / (prec + rec)


def score_ragas_batch(
    rows: list[dict[str, Any]],
) -> list[dict[str, float | None]]:
    """Run Ragas metrics on prepared rows. Returns list of metric dicts per row."""
    from eval.ragas_compat import ensure_ragas_importable

    ensure_ragas_importable()
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import (
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )
    except ImportError as exc:
        raise ImportError(
            "Failed to import Ragas. Install eval deps: "
            "pip install ragas datasets langchain-openai langchain-huggingface. "
            f"Original error: {exc}"
        ) from exc

    from langchain_openai import ChatOpenAI

    llm_kwargs: dict[str, Any] = {
        "model": settings_llm_model(),
        "api_key": settings_llm_api_key(),
        "temperature": 0,
    }
    base_url = settings_llm_base_url()
    if base_url:
        llm_kwargs["base_url"] = base_url
    llm = ChatOpenAI(**llm_kwargs)

    try:
        from langchain_huggingface import HuggingFaceEmbeddings

        embeddings = HuggingFaceEmbeddings(
            model_name=settings_embedding_model(),
            model_kwargs={"device": settings_embedding_device()},
        )
    except ImportError:
        from langchain_openai import OpenAIEmbeddings

        embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            api_key=settings_llm_api_key(),
            base_url=base_url or None,
        )

    ds = Dataset.from_list(rows)
    result = evaluate(
        ds,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=llm,
        embeddings=embeddings,
    )
    df = result.to_pandas()
    out: list[dict[str, float | None]] = []
    for _, row in df.iterrows():
        out.append(
            {
                "faithfulness": _safe_float(row.get("faithfulness")),
                "answer_relevancy": _safe_float(row.get("answer_relevancy")),
                "context_precision": _safe_float(row.get("context_precision")),
                "context_recall": _safe_float(row.get("context_recall")),
            }
        )
    return out


def _safe_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
        if f != f:
            return None
        return f
    except (TypeError, ValueError):
        return None


def settings_llm_model() -> str:
    from config.settings import settings

    return settings.llm_model


def settings_llm_api_key() -> str:
    from config.settings import settings

    return settings.llm_api_key


def settings_llm_base_url() -> str:
    from config.settings import settings

    return settings.llm_base_url


def settings_embedding_model() -> str:
    from config.settings import settings

    return settings.embedding_model


def settings_embedding_device() -> str:
    from config.settings import settings

    return settings.embedding_device
