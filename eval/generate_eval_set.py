from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import settings
from eval.question_bank import (
    CORPUS_META_QUESTIONS,
    CURATED_FACT_CHECK,
    CURATED_OPINION,
    GRAPH_QUESTIONS,
    HYBRID_QUESTIONS,
    MULTIMODAL_QUESTIONS,
)
from eval.schemas import EvalRecord

INTENT_QUOTAS: dict[str, int] = {
    "fact_check": 40,
    "opinion": 25,
    "multimodal": 12,
    "graph_query": 10,
    "hybrid": 8,
    "corpus_meta": 5,
}


def _curated_items(
    pool: list[tuple[str, str, list[str]]],
    prefix: str,
    intent: str,
    n: int,
    *,
    notes: str = "",
) -> list[EvalRecord]:
    if len(pool) < n:
        raise ValueError(
            f"Curated pool for {intent} has {len(pool)} items but quota is {n}. "
            "Add more questions to eval/question_bank.py."
        )
    items: list[EvalRecord] = []
    for i, (question, ground_truth, doc_ids) in enumerate(pool[:n]):
        record: EvalRecord = {
            "id": f"{prefix}_{i+1:03d}",
            "question": question,
            "ground_truth": ground_truth,
            "intent_type": intent,  # type: ignore[assignment]
            "relevant_doc_ids": doc_ids,
        }
        if notes:
            record["notes"] = notes
        items.append(record)
    return items


def generate_eval_set(*, seed: int = 42) -> list[EvalRecord]:
    _ = seed
    items: list[EvalRecord] = []
    items.extend(
        _curated_items(CORPUS_META_QUESTIONS, "eval_meta", "corpus_meta", INTENT_QUOTAS["corpus_meta"])
    )
    items.extend(
        _curated_items(CURATED_FACT_CHECK, "eval_fc", "fact_check", INTENT_QUOTAS["fact_check"])
    )
    items.extend(
        _curated_items(
            CURATED_OPINION,
            "eval_op",
            "opinion",
            INTENT_QUOTAS["opinion"],
            notes="观点/流派",
        )
    )
    items.extend(
        _curated_items(MULTIMODAL_QUESTIONS, "eval_mm", "multimodal", INTENT_QUOTAS["multimodal"])
    )
    items.extend(
        _curated_items(GRAPH_QUESTIONS, "eval_gq", "graph_query", INTENT_QUOTAS["graph_query"])
    )
    items.extend(
        _curated_items(HYBRID_QUESTIONS, "eval_hy", "hybrid", INTENT_QUOTAS["hybrid"])
    )
    return items


def save_eval_set(path: Path, items: list[EvalRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def load_eval_set(path: Path) -> list[EvalRecord]:
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[return-value]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Generate P5 eval set v3 (user-facing questions)")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=settings.project_root / "data" / "eval" / "eval_set.json",
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    items = generate_eval_set(seed=args.seed)
    save_eval_set(args.output, items)
    counts: dict[str, int] = {}
    for item in items:
        counts[item["intent_type"]] = counts.get(item["intent_type"], 0) + 1
    print(f"Wrote {len(items)} items to {args.output}")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
