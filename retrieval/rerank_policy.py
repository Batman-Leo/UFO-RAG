from __future__ import annotations

from typing import Any

from config.settings import settings


def should_skip_rerank(
    hits: list[dict[str, Any]],
    *,
    final_k: int,
) -> tuple[bool, str]:
    """Decide whether vector scores are strong enough to skip cross-encoder rerank."""
    if not settings.rerank_dynamic_enabled or not hits:
        return False, "dynamic_disabled_or_empty"

    check_k = min(max(final_k, 5), len(hits))
    scores = [float(h.get("score", 0.0)) for h in hits[:check_k]]
    if len(scores) < 2:
        return True, "single_hit"

    spread = max(scores) - min(scores)
    min_score = min(scores)
    top_score = scores[0]
    top3 = scores[:3]

    if (
        min_score >= settings.rerank_skip_min_score
        and spread <= settings.rerank_skip_max_spread
    ):
        return True, f"high_confident_top_{check_k}"

    if len(top3) >= 3 and (max(top3) - min(top3)) <= settings.rerank_trigger_tight_spread:
        return False, "tight_score_cluster"

    if top_score < settings.rerank_trigger_low_score:
        return False, "low_top_score"

    if len(scores) >= 2 and (scores[0] - scores[1]) <= settings.rerank_trigger_tight_spread:
        return False, "top_two_ambiguous"

    return False, "default_rerank"
