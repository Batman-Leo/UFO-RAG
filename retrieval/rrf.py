"""Reciprocal Rank Fusion for merging heterogeneous retrieval lists."""
from __future__ import annotations

from typing import Callable, TypeVar

T = TypeVar("T")

DEFAULT_RRF_K = 60


def reciprocal_rank_fusion(
    ranked_lists: list[list[T]],
    *,
    k: int = DEFAULT_RRF_K,
    top_k: int = 8,
    key_fn: Callable[[T], str],
) -> list[T]:
    """Fuse multiple ranked lists with RRF; return top_k unique items."""
    if not ranked_lists:
        return []
    if len(ranked_lists) == 1:
        seen: set[str] = set()
        out: list[T] = []
        for item in ranked_lists[0]:
            key = key_fn(item)
            if key in seen:
                continue
            seen.add(key)
            out.append(item)
            if len(out) >= top_k:
                break
        return out

    scores: dict[str, float] = {}
    items: dict[str, T] = {}
    for lst in ranked_lists:
        for rank, item in enumerate(lst, start=1):
            key = key_fn(item)
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            if key not in items:
                items[key] = item

    ordered_keys = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [items[key] for key in ordered_keys[:top_k]]
