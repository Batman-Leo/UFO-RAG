from __future__ import annotations

import time
from typing import Any

from agents.multimodal_constraints import MultimodalConstraints, filter_multimodal_hits
from agents.state import AgentState, Citation, RetrievalResult, TrajectoryStep
from agents.temporal import filter_hits_for_temporal, parse_temporal_constraint
from rag.citations import build_citations
from rag.cross_validate import cross_validate


def _results_to_hits(results: list[RetrievalResult]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for r in results:
        meta = r["metadata"]
        hit: dict[str, Any] = {
            "text": r["content"],
            "source": meta.get("source"),
            "page": meta.get("page"),
            "doc_id": meta.get("doc_id"),
            "corpus": meta.get("corpus"),
            "chunk_index": meta.get("chunk_index"),
            "has_redactions": meta.get("has_redactions", False),
            "score": r["score"],
            "rerank_score": r["score"],
            "source_type": r.get("source_type"),
        }
        if meta.get("asset_url"):
            hit["asset_url"] = meta["asset_url"]
        if meta.get("agency"):
            hit["agency"] = meta["agency"]
        if meta.get("title"):
            hit["title"] = meta["title"]
        if meta.get("source_corpus"):
            hit["source_corpus"] = meta["source_corpus"]
        if meta.get("mission"):
            hit["mission"] = meta["mission"]
        if meta.get("title_zh"):
            hit["title_zh"] = meta["title_zh"]
        if meta.get("description_zh"):
            hit["description_zh"] = meta["description_zh"]
        if meta.get("source_pdf"):
            hit["source_pdf"] = meta["source_pdf"]
        if meta.get("source_url"):
            hit["source_url"] = meta["source_url"]
        if meta.get("event_year") is not None:
            hit["event_year"] = meta["event_year"]
        if meta.get("year") is not None:
            hit["year"] = meta["year"]
        if meta.get("graph_path"):
            hit["graph_path"] = meta["graph_path"]
        hits.append(hit)
    return hits


def _citations_to_typed(citations: list[dict[str, Any]]) -> list[Citation]:
    typed: list[Citation] = []
    for c in citations:
        typed.append(
            Citation(
                index=c["index"],
                source=c["source"],
                locator=c["locator"],
                excerpt=c["excerpt"],
                confidence=c["confidence"],
                corpus=c.get("corpus"),
                page=c.get("page"),
                doc_id=c.get("doc_id"),
                score=c.get("score"),
            )
        )
    return typed


def fact_checker_node(state: AgentState) -> AgentState:
    start = time.perf_counter()
    results = state.get("retrieval_results", [])
    hits = _results_to_hits(results)
    query = state.get("retrieval_query") or state.get("user_query") or ""
    temporal = parse_temporal_constraint(query)
    if temporal is not None:
        before = len(hits)
        hits = filter_hits_for_temporal(hits, temporal)
        # Re-pack event_year onto hit root for generator/citations consumers.
        for h in hits:
            meta = h.get("metadata") if isinstance(h.get("metadata"), dict) else {}
            if meta.get("event_year") is not None and h.get("event_year") is None:
                h["event_year"] = meta["event_year"]
            if meta.get("year") is not None and h.get("year") is None:
                h["year"] = meta["year"]
        filtered_n = before - len(hits)
    else:
        filtered_n = 0
    mm_raw = state.get("multimodal_constraints")
    constraints = (
        MultimodalConstraints.from_dict(mm_raw) if isinstance(mm_raw, dict) else None
    )
    if constraints:
        mm_hits = [h for h in hits if h.get("corpus") == "multimodal" and h.get("asset_url")]
        other = [h for h in hits if h not in mm_hits]
        hits = other + filter_multimodal_hits(mm_hits, constraints)
    citations_raw = build_citations(hits)
    citations = _citations_to_typed(citations_raw)

    cv = cross_validate(
        hits,
        intent_type=state.get("intent_type"),
        query=state.get("user_query", ""),
    )
    confidence_levels = [c["confidence"] for c in citations]
    cross_notes = cv.notes

    duration_ms = (time.perf_counter() - start) * 1000
    step: TrajectoryStep = {
        "agent": "Fact-Checker/Synthesizer",
        "input_summary": f"{len(results)} retrieval results",
        "output_summary": (
            f"{len(citations)} citations, "
            f"conflicts={'yes' if cv.has_conflict else 'no'}"
            + (f", temporal_filtered={filtered_n}" if temporal is not None else "")
        ),
        "duration_ms": round(duration_ms, 2),
        "details": {
            "confidence_levels": confidence_levels,
            "confidence_stats": cv.stats,
            "cross_validation_notes": cross_notes,
            "conflicts": cv.conflicts,
            "has_conflict": cv.has_conflict,
            "summary_line": cv.summary_line,
            "temporal_constraint": (
                {
                    "relation": temporal.relation,
                    "anchor": temporal.anchor_name,
                    "year": temporal.anchor_year,
                    "dropped": filtered_n,
                }
                if temporal is not None
                else None
            ),
        },
    }
    trajectory = list(state.get("trajectory", []))
    trajectory.append(step)

    return {
        **state,
        "hits": hits,
        "citations": citations,
        "confidence_levels": confidence_levels,
        "cross_validation_notes": cross_notes,
        "final_answer": "",
        "trajectory": trajectory,
    }
