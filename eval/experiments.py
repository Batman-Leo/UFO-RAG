from __future__ import annotations

from dataclasses import dataclass

from eval.schemas import ExperimentId


@dataclass(frozen=True)
class ExperimentSpec:
    id: ExperimentId
    label: str
    reranker: bool = False
    query_rewrite: bool = False
    use_graph: bool = False
    full_pipeline: bool = False
    full_context: bool = False


EXPERIMENTS: dict[ExperimentId, ExperimentSpec] = {
    "E0": ExperimentSpec(
        "E0",
        "纯向量检索（无 Reranker / QR / Graph）",
        reranker=False,
    ),
    "E1": ExperimentSpec(
        "E1",
        "E0 + Qwen3-Reranker-8B (SiliconFlow)",
        reranker=True,
    ),
    "E2": ExperimentSpec(
        "E2",
        "E1 + Query Rewriting",
        reranker=True,
        query_rewrite=True,
    ),
    "E3": ExperimentSpec(
        "E3",
        "E2 + GraphRAG",
        reranker=True,
        query_rewrite=True,
        use_graph=True,
    ),
    "E4": ExperimentSpec(
        "E4",
        "完整 Multi-Agent Pipeline",
        full_pipeline=True,
    ),
    "EF": ExperimentSpec(
        "EF",
        "全量语料入上下文（无检索）",
        full_context=True,
    ),
}


def get_experiment(exp_id: str) -> ExperimentSpec:
    key = exp_id.upper()
    if key not in EXPERIMENTS:
        raise ValueError(f"Unknown experiment {exp_id!r}; choose from {list(EXPERIMENTS)}")
    return EXPERIMENTS[key]  # type: ignore[index]
