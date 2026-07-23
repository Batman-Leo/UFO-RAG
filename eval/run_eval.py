from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import settings
from eval.answer import generate_answer_async
from eval.experiments import EXPERIMENTS, get_experiment
from eval.generate_eval_set import load_eval_set
from eval.merge_results import parse_shard, shard_items
from eval.metrics import citation_accuracy, lexical_overlap, score_ragas_batch
from eval.report import aggregate_results, comparison_markdown, save_run_outputs
from eval.retrieval_runner import contexts_from_hits, retrieve_for_experiment
from eval.schemas import EvalRecord, EvalRunResult


async def _run_one(
    spec_id: str,
    item: EvalRecord,
    *,
    top_k: int,
    skip_llm: bool,
) -> EvalRunResult:
    spec = get_experiment(spec_id)
    result: EvalRunResult = {
        "id": item["id"],
        "experiment": spec_id,
        "question": item["question"],
    }
    try:
        t0 = time.perf_counter()
        hits, debug = retrieve_for_experiment(spec, item, top_k=top_k)
        contexts = contexts_from_hits(hits)
        if skip_llm:
            answer = "(skipped)"
        else:
            answer = await generate_answer_async(
                item["question"],
                hits,
                intent_type=str(debug.get("intent_type") or item.get("intent_type")),
            )
        total_ms = (time.perf_counter() - t0) * 1000

        result.update(
            {
                "answer": answer,
                "contexts": contexts,
                "retrieved_doc_ids": list(
                    {str(h.get("doc_id")) for h in hits if h.get("doc_id")}
                ),
                "intent_type": str(debug.get("intent_type", "")),
                "latency_ms": round(total_ms, 2),
                "citation_accuracy": citation_accuracy(item, hits),
                "lexical_overlap": lexical_overlap(answer, item.get("ground_truth", ""))
                if not skip_llm
                else None,
            }
        )
    except Exception as exc:
        result["error"] = str(exc)
    return result


def _print_progress(done: int, total: int, row: EvalRunResult) -> None:
    latency = row.get("latency_ms")
    latency_s = f"{latency / 1000:.1f}s" if latency is not None else "?"
    err = " ERROR" if row.get("error") else ""
    print(
        f"  [{done:3d}/{total}] {row.get('id')} "
        f"intent={row.get('intent_type', '?')} {latency_s}{err}",
        flush=True,
    )


async def run_experiment(
    spec_id: str,
    items: list[EvalRecord],
    *,
    top_k: int = 5,
    skip_llm: bool = False,
    use_ragas: bool = False,
    workers: int = 1,
    show_progress: bool = True,
) -> tuple[list[EvalRunResult], str | None]:
    total = len(items)
    results: list[EvalRunResult | None] = [None] * total
    workers = max(1, workers)
    sem = asyncio.Semaphore(workers)
    done = 0
    lock = asyncio.Lock()

    async def _run_index(index: int, item: EvalRecord) -> None:
        nonlocal done
        async with sem:
            row = await _run_one(spec_id, item, top_k=top_k, skip_llm=skip_llm)
        async with lock:
            results[index] = row
            done += 1
            if show_progress:
                _print_progress(done, total, row)

    await asyncio.gather(*(_run_index(i, item) for i, item in enumerate(items)))
    ordered: list[EvalRunResult] = [r for r in results if r is not None]

    if use_ragas and not skip_llm:
        ragas_rows = []
        indices = []
        for i, row in enumerate(ordered):
            if row.get("error") or not row.get("answer"):
                continue
            item = items[i]
            ragas_rows.append(
                {
                    "question": row["question"],
                    "answer": row["answer"],
                    "contexts": row.get("contexts") or [""],
                    "ground_truth": item.get("ground_truth", ""),
                }
            )
            indices.append(i)
        if ragas_rows:
            try:
                print(f"\n  Ragas scoring {len(ragas_rows)} items...", flush=True)
                scores = score_ragas_batch(ragas_rows)
                for idx, sc in zip(indices, scores):
                    ordered[idx].update(sc)
            except ImportError as exc:
                return ordered, str(exc)
            except Exception as exc:
                return ordered, f"Ragas evaluation failed: {exc}"
    return ordered, None


def _parse_experiments(args: argparse.Namespace) -> list[str]:
    if args.all:
        return list(EXPERIMENTS.keys())
    return [part.strip().upper() for part in str(args.experiment).split(",") if part.strip()]


def _save_shard_outputs(
    out_dir: Path,
    experiment: str,
    shard_index: int,
    results: list[EvalRunResult],
    summary: dict,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    detail_name = f"{experiment}_shard{shard_index}_details.json"
    metrics_name = f"{experiment}_shard{shard_index}_metrics.json"
    (out_dir / detail_name).write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out_dir / metrics_name).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote shard {out_dir / detail_name}")


async def async_main() -> int:
    parser = argparse.ArgumentParser(description="Run P5 Ragas evaluation experiments")
    parser.add_argument(
        "--experiment",
        default="E2",
        help="E1|E2|E3 or comma list (e.g. E2,E3)",
    )
    parser.add_argument("--all", action="store_true", help="Run all registered experiments")
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=settings.project_root / "data" / "eval" / "eval_set.json",
    )
    parser.add_argument(
        "--intent",
        default=None,
        help="Only evaluate items with this intent_type (e.g. graph_query)",
    )
    parser.add_argument(
        "--exclude-intent",
        default=None,
        help="Skip items with this intent_type (e.g. graph_query). Comma-separated OK.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Max items (0 = all)")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--skip-llm", action="store_true", help="Retrieval-only (no answer generation)")
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Concurrent eval items in one process (default 1). Try 4 for E2.",
    )
    parser.add_argument(
        "--shard",
        type=str,
        default=None,
        metavar="K/N",
        help="Run shard K of N for multi-terminal parallel (e.g. 0/4). Skips Ragas; merge with eval/merge_eval.py",
    )
    parser.add_argument(
        "--ragas",
        action="store_true",
        help="Run Ragas metrics (requires: pip install ragas datasets langchain-openai langchain-huggingface)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.project_root / "eval" / "results",
    )
    parser.add_argument("--quiet", action="store_true", help="Disable per-item progress lines")
    args = parser.parse_args()

    if not args.eval_set.exists():
        print(f"Eval set missing: {args.eval_set}")
        print("Run: python eval/generate_eval_set.py")
        return 1

    items = load_eval_set(args.eval_set)
    if args.intent:
        intent_filter = str(args.intent).strip()
        items = [i for i in items if i.get("intent_type") == intent_filter]
        if not items:
            print(f"No eval items with intent_type={intent_filter!r}")
            return 1
    if args.exclude_intent:
        excluded = {
            part.strip()
            for part in str(args.exclude_intent).split(",")
            if part.strip()
        }
        items = [i for i in items if i.get("intent_type") not in excluded]
        if not items:
            print(f"No eval items left after excluding {sorted(excluded)}")
            return 1
    if args.limit > 0:
        items = items[: args.limit]

    shard_index: int | None = None
    shard_total: int | None = None
    if args.shard:
        shard_index, shard_total = parse_shard(args.shard)
        items = shard_items(items, shard_index, shard_total)
        if args.ragas:
            print("Note: --ragas ignored for shard runs; merge shards then run eval/merge_eval.py --ragas")

    experiments = _parse_experiments(args)
    for exp in experiments:
        if exp not in EXPERIMENTS:
            print(f"Unknown experiment {exp!r}; choose from {list(EXPERIMENTS)}")
            return 1
    summaries: dict[str, dict] = {}

    exclude_label = ""
    if args.exclude_intent:
        exclude_label = f", exclude={args.exclude_intent}"

    for exp in experiments:
        shard_label = f" shard {shard_index}/{shard_total}" if shard_index is not None else ""
        worker_label = f", workers={args.workers}" if args.workers > 1 else ""
        intent_label = f", intent={args.intent}" if args.intent else ""
        print(
            f"\n=== {exp}: {EXPERIMENTS[exp].label}{shard_label} "
            f"({len(items)} items{worker_label}{intent_label}{exclude_label}) ===",
            flush=True,
        )
        use_ragas = args.ragas and shard_index is None
        results, ragas_err = await run_experiment(
            exp,
            items,
            top_k=args.top_k,
            skip_llm=args.skip_llm,
            use_ragas=use_ragas,
            workers=args.workers,
            show_progress=not args.quiet,
        )
        summary = aggregate_results(results)
        summary["experiment"] = exp
        summary["label"] = EXPERIMENTS[exp].label
        if args.exclude_intent:
            summary["excluded_intents"] = [
                p.strip() for p in str(args.exclude_intent).split(",") if p.strip()
            ]
        if shard_index is not None:
            summary["shard"] = f"{shard_index}/{shard_total}"
        if ragas_err:
            summary["ragas_skipped"] = ragas_err
        elif use_ragas:
            summary["ragas_skipped"] = None
        summaries[exp] = summary

        if shard_index is not None:
            _save_shard_outputs(args.output_dir, exp, shard_index, results, summary)
        else:
            if args.intent:
                name_suffix = f"_{str(args.intent).replace('/', '_')}"
            elif args.exclude_intent:
                parts = [
                    p.strip().replace("/", "_")
                    for p in str(args.exclude_intent).split(",")
                    if p.strip()
                ]
                name_suffix = f"_no_{'_'.join(parts)}"
            else:
                name_suffix = ""
            save_run_outputs(
                args.output_dir,
                exp,
                results,
                summary,
                name_suffix=name_suffix,
            )
        print(json.dumps(summary, ensure_ascii=False, indent=2))

    if len(experiments) > 1 and shard_index is None:
        table = comparison_markdown(summaries)
        if args.intent:
            # Avoid clobbering the full-set E1/E2 comparison table.
            safe = str(args.intent).replace("/", "_")
            comp_path = args.output_dir / f"comparison_table_{safe}.md"
            header = (
                f"# Intent `{args.intent}` 切片对比（{', '.join(experiments)}，n={len(items)}）\n\n"
            )
            comp_path.write_text(header + table, encoding="utf-8")
            # Also append a short section onto the main comparison table if present.
            main_path = args.output_dir / "comparison_table.md"
            if main_path.exists():
                existing = main_path.read_text(encoding="utf-8").rstrip()
                section = f"\n\n## {args.intent} slice（{', '.join(experiments)}）\n\n" + table
                marker = f"## {args.intent} slice"
                if marker in existing:
                    existing = existing.split(marker)[0].rstrip()
                main_path.write_text(existing + section + "\n", encoding="utf-8")
                print(f"\nUpdated {main_path} (+ {args.intent} slice)")
        else:
            comp_path = args.output_dir / "comparison_table.md"
            comp_path.write_text(table, encoding="utf-8")
        print(f"\nWrote {comp_path}")

    if shard_index is not None:
        print(
            f"\nShard {shard_index}/{shard_total} done. "
            f"When all shards finish: python eval/merge_eval.py --experiment {experiments[0]} --ragas"
        )

    return 0


def main() -> None:
    raise SystemExit(asyncio.run(async_main()))


if __name__ == "__main__":
    main()
