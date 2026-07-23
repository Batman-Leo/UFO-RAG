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
from retrieval.reranker import rerank_hits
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
    if hit.get("event_year") is not None:
        meta["event_year"] = hit.get("event_year")
    if hit.get("year") is not None:
        meta["year"] = hit.get("year")
    return RetrievalResult(
        task_id=task["task_id"],
        source_type=source_type,  # type: ignore[arg-type]
        content=hit.get("text", ""),
        metadata=meta,
        score=float(hit.get("rerank_score", hit.get("score", 0.0))),
    )


def _corpus_for_doc_id(doc_id: str) -> str:
    return "opinion" if doc_id in {"aliens", "bashar"} else "declassified"


def _graph_to_hits(task: SubTask, graph_payload: dict[str, Any]) -> list[RetrievalResult]:
    results: list[RetrievalResult] = []
    paths = graph_payload.get("paths", [])
    documents = graph_payload.get("documents", [])
    events = graph_payload.get("events", [])

    # Temporal Event hits first — high priority for before/after questions.
    for idx, ev in enumerate(events):
        name = ev.get("name") or "Event"
        year = ev.get("year")
        date = ev.get("date") or year
        corpus = ev.get("corpus") or "declassified"
        if corpus not in ("opinion", "declassified"):
            corpus = "declassified"
        content = (
            f"图谱时间线事件: {name}（年份={year}，日期={date}）"
            f"；语料={corpus}"
        )
        if ev.get("doc_id"):
            content += f"；关联文档={ev.get('doc_id')}"
        results.append(
            _hit_to_result(
                task,
                {
                    "text": content,
                    "source": ev.get("source") or "knowledge_graph",
                    "page": None,
                    "doc_id": ev.get("doc_id") or f"event:{name}",
                    "corpus": corpus,
                    "score": 0.92 - idx * 0.01,
                    "event_year": year,
                    "year": year,
                    "graph_path": graph_payload.get("reasoning"),
                },
                source_type="graph",
            )
        )

    for idx, doc in enumerate(documents):
        doc_id = doc.get("doc_id", "")
        matched = doc.get("matched_entities") or []
        doc_corpus = (
            doc.get("corpus")
            or doc.get("classification_level")
            or _corpus_for_doc_id(str(doc_id))
        )
        if doc_corpus not in ("opinion", "declassified"):
            doc_corpus = _corpus_for_doc_id(str(doc_id))
        content = (
            f"图谱命中文档: {doc.get('title') or doc_id} "
            f"({doc.get('source', '')}) [{doc_corpus}]"
        )
        if matched:
            content += f"；关联实体: {', '.join(matched)}"
        chunk_hits = vector_search(doc_id, corpus=doc_corpus, top_k=2)
        if chunk_hits:
            content += f"\n\n{chunk_hits[0].get('text', '')[:500]}"
        # Supplement tier: score below typical vector hits (0.7–0.9) so graph
        # results don't displace more-relevant vector chunks in the top-k ranking.
        # But when temporal events already present, keep docs lower.
        base = 0.55 if events else 0.60
        results.append(
            _hit_to_result(
                task,
                {
                    "text": content,
                    "source": doc.get("source") or doc_id,
                    "page": None,
                    "doc_id": doc_id,
                    "corpus": doc_corpus,
                    "score": base - idx * 0.02,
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


def _result_to_hit(item: RetrievalResult) -> dict[str, Any]:
    meta = dict(item.get("metadata") or {})
    hit = {
        "text": item.get("content", ""),
        "score": float(item.get("score", 0.0)),
        "source": meta.get("source"),
        "page": meta.get("page"),
        "doc_id": meta.get("doc_id"),
        "corpus": meta.get("corpus"),
        "chunk_index": meta.get("chunk_index"),
        "has_redactions": meta.get("has_redactions", False),
        "_task_id": item.get("task_id"),
        "_source_type": item.get("source_type", "vector"),
    }
    for key in (
        "asset_url",
        "agency",
        "title",
        "mission",
        "shapes",
        "source_corpus",
        "title_zh",
        "description_zh",
        "source_pdf",
        "source_url",
        "graph_path",
        "document_metadata",
    ):
        if meta.get(key) is not None:
            hit[key] = meta[key]
    return hit


def _hit_back_to_result(hit: dict[str, Any]) -> RetrievalResult:
    task_id = hit.pop("_task_id", "hybrid")
    source_type = hit.pop("_source_type", "vector")
    stub: SubTask = {
        "task_id": str(task_id),
        "task_type": "vector_search",
        "corpus": hit.get("corpus") or "all",  # type: ignore[typeddict-item]
        "query": "",
        "params": {},
    }
    return _hit_to_result(stub, hit, source_type=str(source_type))


def _select_hybrid_quota(
    ranked: list[RetrievalResult],
    *,
    final_k: int | None = None,
    min_per_corpus: int | None = None,
) -> list[RetrievalResult]:
    """Pick final hybrid hits: declassified≥min and opinion≥min, then fill to final_k."""
    final_k = final_k if final_k is not None else settings.hybrid_final_k
    min_per = (
        min_per_corpus
        if min_per_corpus is not None
        else settings.hybrid_min_per_corpus
    )
    dc = [r for r in ranked if (r.get("metadata") or {}).get("corpus") == "declassified"]
    op = [r for r in ranked if (r.get("metadata") or {}).get("corpus") == "opinion"]
    other = [
        r
        for r in ranked
        if (r.get("metadata") or {}).get("corpus") not in ("declassified", "opinion")
    ]

    picked: list[RetrievalResult] = []
    seen: set[str] = set()

    def _take(pool: list[RetrievalResult], n: int) -> None:
        for item in pool:
            if len(picked) >= final_k or n <= 0:
                return
            key = _result_key(item)
            if key in seen:
                continue
            seen.add(key)
            picked.append(item)
            n -= 1

    _take(dc, min_per)
    _take(op, min_per)
    # Top up from remaining of each side, then other, then full ranked order.
    _take(dc, final_k - len(picked))
    _take(op, final_k - len(picked))
    _take(other, final_k - len(picked))
    _take(ranked, final_k - len(picked))
    return picked[:final_k]


def _merge_retrieval_results(
    bundles: list[tuple[SubTask, list[RetrievalResult], dict[str, Any] | None]],
    *,
    intent_type: str | None,
) -> list[RetrievalResult]:
    """Merge sub-task hits.

    Hybrid: mix ANN lists (no RRF) → unified rerank → quota pick hybrid_final_k
    with ≥hybrid_min_per_corpus from each of declassified/opinion.
    """
    vector_lists: list[list[RetrievalResult]] = []
    other: list[RetrievalResult] = []
    hybrid_query = ""
    for task, results, _ in bundles:
        if task["task_type"] == "vector_search":
            vector_lists.append(results)
            if not hybrid_query:
                hybrid_query = task.get("query") or ""
        else:
            other.extend(results)

    if intent_type == "hybrid" and len(vector_lists) >= 2:
        mixed = _dedupe_results([r for lst in vector_lists for r in lst])
        if settings.reranker_enabled and mixed:
            hits = [_result_to_hit(r) for r in mixed]
            reranked_hits = rerank_hits(
                hybrid_query,
                hits,
                top_k=len(hits),
            )
            ranked = [_hit_back_to_result(h) for h in reranked_hits]
        else:
            ranked = mixed
        merged = _select_hybrid_quota(ranked)
        if other:
            return _dedupe_results(merged + other)[: settings.hybrid_final_k]
        return merged

    cap = settings.rerank_top_k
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
