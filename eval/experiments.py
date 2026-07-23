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
    global_baseline: bool = False
    # top_k controls final chunks returned to LLM; overrides settings.rerank_top_k for eval
    top_k: int = 5


EXPERIMENTS: dict[ExperimentId, ExperimentSpec] = {
    "E1": ExperimentSpec(
        "E1",
        "全局混合检索 Baseline（无路由，文本@20+图片@3→Rerank@8）",
        reranker=True,
        global_baseline=True,
        top_k=8,
    ),
    "E2": ExperimentSpec(
        "E2",
        "完整 Multi-Agent Pipeline",
        full_pipeline=True,
        use_graph=True,
    ),
    "E3": ExperimentSpec(
        "E3",
        "Pipeline 无图谱（graph_query→全库文本检索：官方+观点）",
        full_pipeline=True,
        use_graph=False,
    ),
}


def get_experiment(exp_id: str) -> ExperimentSpec:
    key = exp_id.upper()
    if key not in EXPERIMENTS:
        raise ValueError(f"Unknown experiment {exp_id!r}; choose from {list(EXPERIMENTS)}")
    return EXPERIMENTS[key]  # type: ignore[index]
