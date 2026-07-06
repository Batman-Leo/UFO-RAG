from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import settings
from eval.experiments import EXPERIMENTS
from eval.generate_eval_set import load_eval_set
from eval.merge_results import discover_shard_files, load_shard_files, merge_results_by_eval_order
from eval.metrics import score_ragas_batch
from eval.report import aggregate_results, save_run_outputs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge parallel eval shards and optionally run Ragas"
    )
    parser.add_argument("--experiment", default="E2")
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=settings.project_root / "data" / "eval" / "eval_set.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.project_root / "eval" / "results",
    )
    parser.add_argument(
        "--shard-files",
        type=Path,
        nargs="*",
        help="Explicit shard detail JSON paths (default: auto-discover E2_shard*_details.json)",
    )
    parser.add_argument(
        "--ragas",
        action="store_true",
        help="Run Ragas on merged results before writing final metrics",
    )
    args = parser.parse_args()

    exp = args.experiment.upper()
    if exp not in EXPERIMENTS:
        print(f"Unknown experiment {exp}")
        return 1

    shard_paths = list(args.shard_files) if args.shard_files else discover_shard_files(args.output_dir, exp)
    eval_set = load_eval_set(args.eval_set)
    merged = merge_results_by_eval_order(eval_set, load_shard_files(shard_paths))

    ragas_err = None
    if args.ragas:
        ragas_rows = []
        ragas_indices: list[int] = []
        for i, row in enumerate(merged):
            if row.get("error") or not row.get("answer"):
                continue
            item = eval_set[i]
            ragas_rows.append(
                {
                    "question": row["question"],
                    "answer": row["answer"],
                    "contexts": row.get("contexts") or [""],
                    "ground_truth": item.get("ground_truth", ""),
                }
            )
            ragas_indices.append(i)
        if ragas_rows:
            try:
                scores = score_ragas_batch(ragas_rows)
                for idx, sc in zip(ragas_indices, scores):
                    merged[idx].update(sc)
            except ImportError as exc:
                ragas_err = str(exc)
            except Exception as exc:
                ragas_err = f"Ragas evaluation failed: {exc}"

    summary = aggregate_results(merged)
    summary["experiment"] = exp
    summary["label"] = EXPERIMENTS[exp].label  # type: ignore[index]
    summary["merged_from_shards"] = [p.name for p in shard_paths]
    if ragas_err:
        summary["ragas_skipped"] = ragas_err
    elif args.ragas:
        summary["ragas_skipped"] = None

    save_run_outputs(args.output_dir, exp, merged, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nMerged {len(shard_paths)} shards -> {args.output_dir}/{exp}_metrics.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
