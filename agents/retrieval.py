from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from agents.state import AgentState, RetrievalResult, SubTask, TrajectoryStep
from agents.entities import normalize_opinion_query
from config.settings import settings
from retrieval.corpus_inventory import build_inventory_hits
from retrieval.graph_store import graph_search
from retrieval.multimodal import multimodal_search
from retrieval.rrf import reciprocal_rank_fusion
from retrieval.search_service import vector_search


def _hit_to_result(
    task: SubTask,
    hit: dict[str, Any],
    *,
    source_type: str = "vector",
) -> RetrievalResult:
    meta = {
        "source": hit.get("source"),
        "page": hit.get("page"),
        "doc_id": hit.get("doc_id"),
        "corpus": hit.get("corpus"),
        "chunk_index": hit.get("chunk_index"),
        "has_redactions": hit.get("has_redactions", False),
    }
    chunk_meta = hit.get("metadata") or {}
    if chunk_meta:
        meta["document_metadata"] = chunk_meta
    if hit.get("asset_url"):
        meta["asset_url"] = hit.get("asset_url")
    if hit.get("agency"):
        meta["agency"] = hit.get("agency")
    if hit.get("title"):
        meta["title"] = hit.get("title")
    if hit.get("mission"):
        meta["mission"] = hit.get("mission")
    if hit.get("shapes") is not None:
        meta["shapes"] = hit.get("shapes")
    if hit.get("source_corpus"):
        meta["source_corpus"] = hit.get("source_corpus")
    if hit.get("title_zh"):
        meta["title_zh"] = hit.get("title_zh")
    if hit.get("description_zh"):
        meta["description_zh"] = hit.get("description_zh")
    if hit.get("source_pdf"):
        meta["source_pdf"] = hit.get("source_pdf")
    if hit.get("source_url"):
        meta["source_url"] = hit.get("source_url")
    if hit.get("graph_path"):
        meta["graph_path"] = hit.get("graph_path")
    return RetrievalResult(
        task_id=task["task_id"],
        source_type=source_type,  # type: ignore[arg-type]
        content=hit.get("text", ""),
        metadata=meta,
        score=float(hit.get("rerank_score", hit.get("score", 0.0))),
    )


def _graph_to_hits(task: SubTask, graph_payload: dict[str, Any]) -> list[RetrievalResult]:
    results: list[RetrievalResult] = []
    paths = graph_payload.get("paths", [])
    documents = graph_payload.get("documents", [])

    for idx, doc in enumerate(documents):
        doc_id = doc.get("doc_id", "")
        matched = doc.get("matched_entities") or []
        content = (
            f"图谱命中文档: {doc.get('title') or doc_id} "
            f"({doc.get('source', '')})"
        )
        if matched:
            content += f"；关联实体: {', '.join(matched)}"
        chunk_hits = vector_search(doc_id, corpus="declassified", top_k=2)
        if chunk_hits:
            content += f"\n\n{chunk_hits[0].get('text', '')[:500]}"
        # Supplement tier: score below typical vector hits (0.7–0.9) so graph
        # results don't displace more-relevant vector chunks in the top-k ranking.
        results.append(
            _hit_to_result(
                task,
                {
                    "text": content,
                    "source": doc.get("source") or doc_id,
                    "page": None,
                    "doc_id": doc_id,
                    "corpus": "declassified",
                    "score": 0.60 - idx * 0.02,
                    "graph_path": graph_payload.get("reasoning"),
                },
                source_type="graph",
            )
        )

    if not results and paths:
        for idx, path in enumerate(paths[:5]):
            text = f"{path.get('from')} -[{path.get('rel')}]-> {path.get('to')}"
            results.append(
                _hit_to_result(
                    task,
                    {
                        "text": text,
                        "source": "knowledge_graph",
                        "corpus": "graph",
                        "score": 0.45 - idx * 0.05,
                        "graph_path": text,
                    },
                    source_type="graph",
                )
            )
    return results


def _execute_sub_task(task: SubTask) -> tuple[list[RetrievalResult], dict[str, Any] | None]:
    task_type = task["task_type"]
    if task_type == "vector_search":
        corpus = None if task["corpus"] == "all" else task["corpus"]
        top_k = task["params"].get("top_k", 5)
        query = task["query"]
        if corpus == "opinion":
            query = normalize_opinion_query(query)
        use_reranker = task["params"].get("use_reranker", settings.reranker_enabled)
        hits = vector_search(
            query,
            corpus=corpus,
            top_k=top_k,
            use_reranker=use_reranker,
        )
        return [_hit_to_result(task, h) for h in hits], None

    if task_type == "graph_query":
        payload = graph_search(task["query"])
        results = _graph_to_hits(task, payload)
        # Fallback: when graph is reachable but matched 0 documents, add vector
        # search results so graph-intent queries don't return empty context.
        if payload.get("available") and not payload.get("documents"):
            fallback_k = task["params"].get("top_k", settings.rerank_top_k)
            use_rerank = task["params"].get("use_reranker", settings.reranker_enabled)
            fallback_hits = vector_search(
                task["query"],
                corpus="declassified",
                top_k=fallback_k,
                use_reranker=use_rerank,
            )
            for h in fallback_hits:
                results.append(_hit_to_result(task, h, source_type="vector"))
        return results, payload

    if task_type == "multimodal_search":
        exclude = task["params"].get("exclude_missions")
        hits = multimodal_search(
            task["query"],
            top_k=task["params"].get("top_k", 5),
            exclude_missions=exclude,
        )
        return [_hit_to_result(task, h, source_type="multimodal") for h in hits], None

    if task_type == "corpus_inventory":
        hits = build_inventory_hits()
        return [_hit_to_result(task, h) for h in hits], None

    return [], None


def _result_key(item: RetrievalResult) -> str:
    meta = item["metadata"]
    return (
        f"{item['source_type']}:"
        f"{meta.get('doc_id')}:{meta.get('chunk_index')}:"
        f"{meta.get('asset_url')}:"
        f"{item['content'][:80]}"
    )


def _dedupe_results(results: list[RetrievalResult]) -> list[RetrievalResult]:
    seen: set[str] = set()
    unique: list[RetrievalResult] = []
    for item in results:
        meta = item["metadata"]
        key = _result_key(item)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    unique.sort(key=lambda r: r["score"], reverse=True)
    return unique


def _merge_retrieval_results(
    bundles: list[tuple[SubTask, list[RetrievalResult], dict[str, Any] | None]],
    *,
    intent_type: str | None,
) -> list[RetrievalResult]:
    """Merge sub-task hits; hybrid vector paths use RRF then cap to rerank_top_k."""
    vector_lists: list[list[RetrievalResult]] = []
    other: list[RetrievalResult] = []
    for task, results, _ in bundles:
        if task["task_type"] == "vector_search":
            vector_lists.append(results)
        else:
            other.extend(results)

    cap = settings.rerank_top_k
    if intent_type == "hybrid" and len(vector_lists) >= 2:
        merged = reciprocal_rank_fusion(
            vector_lists,
            top_k=cap,
            key_fn=_result_key,
        )
    else:
        merged = _dedupe_results([r for lst in vector_lists for r in lst])

    if other:
        combined = _dedupe_results(merged + other)
        return combined[:cap]
    return merged[:cap]


def execute_sub_tasks_parallel(
    sub_tasks: list[SubTask],
) -> list[tuple[SubTask, list[RetrievalResult], dict[str, Any] | None]]:
    """Concurrent fan-out for hybrid (declassified + opinion) and multimodal add-ons."""
    if not sub_tasks:
        return []
    if len(sub_tasks) <= 1:
        task = sub_tasks[0]
        results, graph_payload = _execute_sub_task(task)
        return [(task, results, graph_payload)]

    workers = min(len(sub_tasks), settings.retrieval_parallel_workers)
    bundles: list[tuple[SubTask, list[RetrievalResult], dict[str, Any] | None]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_execute_sub_task, task): task for task in sub_tasks}
        for future in as_completed(futures):
            task = futures[future]
            results, graph_payload = future.result()
            bundles.append((task, results, graph_payload))
    return bundles


def run_sub_tasks_parallel(sub_tasks: list[SubTask]) -> list[RetrievalResult]:
    """Flat result list for eval runners."""
    all_results: list[RetrievalResult] = []
    for _, results, _ in execute_sub_tasks_parallel(sub_tasks):
        all_results.extend(results)
    return all_results


def retrieval_node(state: AgentState) -> AgentState:
    start = time.perf_counter()
    sub_tasks = state.get("sub_tasks", [])
    task_summaries: list[str] = []
    notes: list[str] = []
    graph_paths: list[dict[str, Any]] = []

    bundles = execute_sub_tasks_parallel(sub_tasks)
    for task, results, graph_payload in bundles:
        task_summaries.append(
            f"{task['task_id']}({task['task_type']}/{task['corpus']}): {len(results)} hits"
        )
        if graph_payload:
            if not graph_payload.get("available"):
                notes.append(graph_payload.get("reasoning", "图谱不可用"))
            else:
                notes.append(f"图谱: {graph_payload.get('reasoning', '')}")
                graph_paths.extend(graph_payload.get("paths", []))
                if graph_payload.get("cypher"):
                    notes.append(f"Cypher: {graph_payload['cypher'][:200]}...")

    merged = _merge_retrieval_results(bundles, intent_type=state.get("intent_type"))
    duration_ms = (time.perf_counter() - start) * 1000

    step: TrajectoryStep = {
        "agent": "Retrieval Specialist",
        "input_summary": f"{len(sub_tasks)} sub-tasks",
        "output_summary": f"{len(merged)} unique hits",
        "duration_ms": round(duration_ms, 2),
        "details": {
            "task_summaries": task_summaries,
            "notes": notes,
            "top_scores": [r["score"] for r in merged[:3]],
        },
    }
    trajectory = list(state.get("trajectory", []))
    trajectory.append(step)

    return {
        **state,
        "retrieval_results": merged,
        "graph_paths": graph_paths,
        "trajectory": trajectory,
    }
