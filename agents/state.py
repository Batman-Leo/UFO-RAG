from __future__ import annotations

from enum import Enum
from typing import Any, Literal, TypedDict


class ConfidenceLevel(str, Enum):
    HIGH = "高可信度"
    MEDIUM = "中可信度"
    OPINION = "观点/流派"
    UNVERIFIED = "未验证"


IntentType = Literal[
    "fact_check",
    "opinion",
    "multimodal",
    "graph_query",
    "hybrid",
    "corpus_meta",
]

TaskType = Literal["vector_search", "graph_query", "multimodal_search", "corpus_inventory"]
CorpusType = Literal["declassified", "opinion", "all"]


class SubTask(TypedDict):
    task_id: str
    task_type: TaskType
    corpus: CorpusType
    query: str
    params: dict[str, Any]


class RetrievalResult(TypedDict):
    task_id: str
    source_type: Literal["vector", "graph", "multimodal"]
    content: str
    metadata: dict[str, Any]
    score: float


class Citation(TypedDict):
    index: int
    source: str
    locator: str
    excerpt: str
    confidence: str
    corpus: str | None
    page: int | None
    doc_id: str | None
    score: float | None


class TrajectoryStep(TypedDict):
    agent: str
    input_summary: str
    output_summary: str
    duration_ms: float
    details: dict[str, Any]


class AgentState(TypedDict, total=False):
    user_query: str
    retrieval_query: str
    chat_history: list[dict[str, str]]
    intent_type: IntentType
    sub_tasks: list[SubTask]
    router_reasoning: str
    retrieval_results: list[RetrievalResult]
    graph_paths: list[dict[str, Any]]
    cross_validation_notes: list[str]
    citations: list[Citation]
    confidence_levels: list[str]
    hits: list[dict[str, Any]]
    multimodal_constraints: dict[str, Any]
    final_answer: str
    trajectory: list[TrajectoryStep]
    # E3 ablation: when False, graph_query intent uses vector_search instead of FalkorDB
    use_graph: bool
