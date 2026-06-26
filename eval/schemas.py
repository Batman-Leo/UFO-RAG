from __future__ import annotations

from typing import Literal, TypedDict

IntentType = Literal[
    "fact_check",
    "opinion",
    "multimodal",
    "graph_query",
    "hybrid",
    "corpus_meta",
]

ExperimentId = Literal["E0", "E1", "E2", "E3", "E4", "EF"]


class EvalRecord(TypedDict, total=False):
    id: str
    question: str
    ground_truth: str
    intent_type: IntentType
    relevant_doc_ids: list[str]
    relevant_pages: list[int]
    source_chunk_index: int
    notes: str


class EvalRunResult(TypedDict, total=False):
    id: str
    experiment: str
    question: str
    answer: str
    contexts: list[str]
    retrieved_doc_ids: list[str]
    intent_type: str
    latency_ms: float
    faithfulness: float | None
    answer_relevancy: float | None
    context_precision: float | None
    context_recall: float | None
    citation_accuracy: float | None
    error: str
