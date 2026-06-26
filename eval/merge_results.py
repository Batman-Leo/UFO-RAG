from __future__ import annotations

import json
from pathlib import Path

from eval.generate_eval_set import load_eval_set
from eval.schemas import EvalRecord, EvalRunResult


def parse_shard(spec: str) -> tuple[int, int]:
    """Parse 'K/N' -> (index, total)."""
    parts = spec.strip().split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid shard {spec!r}; expected format K/N e.g. 0/4")
    index, total = int(parts[0]), int(parts[1])
    if total < 1 or index < 0 or index >= total:
        raise ValueError(f"Invalid shard {spec!r}; index must be in [0, {total - 1}]")
    return index, total


def shard_items(items: list[EvalRecord], shard_index: int, shard_total: int) -> list[EvalRecord]:
    """Contiguous split so each shard is a balanced slice of the eval set."""
    if shard_total <= 1:
        return list(items)
    n = len(items)
    start = (n * shard_index) // shard_total
    end = (n * (shard_index + 1)) // shard_total
    return items[start:end]


def merge_results_by_eval_order(
    eval_set: list[EvalRecord],
    shards: list[list[EvalRunResult]],
) -> list[EvalRunResult]:
    """Merge shard outputs in eval-set order."""
    by_id: dict[str, EvalRunResult] = {}
    for part in shards:
        for row in part:
            by_id[row["id"]] = row
    merged: list[EvalRunResult] = []
    missing: list[str] = []
    for item in eval_set:
        row = by_id.get(item["id"])
        if row is None:
            missing.append(item["id"])
            continue
        merged.append(row)
    if missing:
        raise ValueError(f"Missing {len(missing)} eval ids after merge: {missing[:5]}...")
    return merged


def load_shard_files(paths: list[Path]) -> list[list[EvalRunResult]]:
    shards: list[list[EvalRunResult]] = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError(f"Shard file must be a JSON array: {path}")
        shards.append(data)
    return shards


def discover_shard_files(output_dir: Path, experiment: str) -> list[Path]:
    pattern = f"{experiment}_shard*_details.json"
    paths = sorted(output_dir.glob(pattern))
    if not paths:
        raise FileNotFoundError(
            f"No shard files matching {pattern} under {output_dir}"
        )
    return paths
