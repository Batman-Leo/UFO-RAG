from __future__ import annotations

import time
from typing import Any

from agents.fact_checker import _results_to_hits
from agents.graph import run_agent_pipeline
from agents.retrieval import (
    _dedupe_results,
    _execute_sub_task,
    run_sub_tasks_parallel,
)
from agents.router import classify_intent, decompose_tasks
from agents.state import SubTask
from eval.experiments import ExperimentSpec
from eval.full_context import full_context_hits
from eval.schemas import EvalRecord
from rag.query_rewrite import rewrite_for_retrieval
from retrieval.corpus_inventory import build_inventory_hits
from retrieval.global_baseline import global_mixed_retrieve
from retrieval.search_service import vector_search


def _intent_for_item(item: EvalRecord, query: str) -> str:
    if item.get("intent_type"):
        return item["intent_type"]
    intent, _ = classify_intent(query)
    return intent


def _vector_tasks(query: str, intent: str, *, top_k: int, reranker: bool) -> list[SubTask]:
    from agents.router import decompose_tasks as _decompose

    tasks = _decompose(query, intent)  # type: ignore[arg-type]
    filtered: list[SubTask] = []
    for task in tasks:
        if task["task_type"] != "vector_search":
            continue
        params = dict(task["params"])
        params["top_k"] = top_k
        params["use_reranker"] = reranker
        filtered.append(
            SubTask(
                task_id=task["task_id"],
                task_type="vector_search",
                corpus=task["corpus"],
                query=task["query"],
                params=params,
            )
        )
    return filtered


def _run_vector_tasks(tasks: list[SubTask], *, reranker: bool) -> list[dict[str, Any]]:
    normalized: list[SubTask] = []
    for task in tasks:
        if task["task_type"] != "vector_search":
            continue
        params = dict(task["params"])
        params["use_reranker"] = reranker
        normalized.append(
            SubTask(
                task_id=task["task_id"],
                task_type=task["task_type"],
                corpus=task["corpus"],
                query=task["query"],
                params=params,
            )
        )
    merged = run_sub_tasks_parallel(normalized)
    return _results_to_hits(_dedupe_results(merged))


def retrieve_for_experiment(
    spec: ExperimentSpec,
    item: EvalRecord,
    *,
    top_k: int = 5,
    chat_history: list[dict] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return (hits, debug_info) for one eval item.

    spec.top_k takes precedence over the top_k argument when set above the
    default of 5, allowing per-experiment top_k tuning.
    """
    effective_top_k = max(top_k, spec.top_k)
    history = chat_history or []
    question = item["question"]
    start = time.perf_counter()

    if spec.global_baseline:
        hits = global_mixed_retrieve(
            question,
            final_k=effective_top_k,
            use_reranker=spec.reranker,
        )
        elapsed = (time.perf_counter() - start) * 1000
        return hits, {
            "intent_type": item.get("intent_type"),
            "latency_ms": elapsed,
            "mode": "global_baseline",
        }

    if spec.full_context:
        hits = full_context_hits()
        elapsed = (time.perf_counter() - start) * 1000
        return hits, {
            "intent_type": item.get("intent_type", "full_context"),
            "latency_ms": elapsed,
            "mode": "full_context",
        }

    if spec.full_pipeline:
        state = run_agent_pipeline(
            question,
            history,
            skip_query_rewrite=not history,
            use_graph=spec.use_graph,
        )
        elapsed = (time.perf_counter() - start) * 1000
        return state.get("hits", []), {
            "intent_type": state.get("intent_type"),
            "latency_ms": elapsed,
            "mode": "full_pipeline" if spec.use_graph else "full_pipeline_no_graph",
            "use_graph": spec.use_graph,
        }

    query = question
    if spec.query_rewrite:
        query = rewrite_for_retrieval(question, history)

    intent = _intent_for_item(item, query)

    if intent == "corpus_meta":
        hits = build_inventory_hits()
        elapsed = (time.perf_counter() - start) * 1000
        return hits, {"intent_type": intent, "latency_ms": elapsed, "mode": "corpus_inventory"}

    if intent == "multimodal":
        from retrieval.multimodal import multimodal_search

        hits = multimodal_search(query, top_k=effective_top_k)
        elapsed = (time.perf_counter() - start) * 1000
        return hits, {"intent_type": intent, "latency_ms": elapsed, "mode": "multimodal"}

    if intent == "graph_query" and spec.use_graph:
        task = decompose_tasks(query, "graph_query")[0]
        results, graph_payload = _execute_sub_task(task)
        hits = _results_to_hits(_dedupe_results(results))
        # Fallback to vector when graph found no documents (sparse 35-node graph)
        if not hits:
            hits = vector_search(
                query,
                corpus="declassified",
                top_k=effective_top_k,
                use_reranker=spec.reranker,
            )
        elapsed = (time.perf_counter() - start) * 1000
        mode = "graph+vector_fallback" if not (graph_payload or {}).get("documents") else "graph"
        return hits, {"intent_type": intent, "latency_ms": elapsed, "mode": mode}

    if intent == "hybrid":
        tasks = _vector_tasks(query, "hybrid", top_k=effective_top_k, reranker=spec.reranker)
        hits = _run_vector_tasks(tasks, reranker=spec.reranker)
        elapsed = (time.perf_counter() - start) * 1000
        return hits, {"intent_type": intent, "latency_ms": elapsed, "mode": "hybrid_vector"}

    corpus = "declassified" if intent == "fact_check" else "opinion" if intent == "opinion" else None
    hits = vector_search(
        query,
        corpus=corpus,
        top_k=effective_top_k,
        use_reranker=spec.reranker,
    )
    elapsed = (time.perf_counter() - start) * 1000
    return hits, {"intent_type": intent, "latency_ms": elapsed, "mode": "vector", "corpus": corpus}


def contexts_from_hits(hits: list[dict[str, Any]]) -> list[str]:
    from rag.citations import format_context_block
    from rag.text_clean import strip_display_noise

    if not hits:
        return []
    if len(hits) == 1 and hits[0].get("doc_id") == "full_corpus":
        return [hits[0].get("text", "")]
    block = format_context_block(hits)
    if not block.strip():
        return [strip_display_noise(h.get("text", "") or "") for h in hits if h.get("text")]
    return [block]
