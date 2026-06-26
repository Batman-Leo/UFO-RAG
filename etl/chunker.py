from __future__ import annotations

from dataclasses import dataclass, asdict, field
from typing import Any

from config.settings import settings
from etl.clean import clean_block_text
from etl.nlp_chunker import chunk_text_by_sentences, count_tokens
from etl.parser import ParsedDocument
from etl.redact import clean_redactions


@dataclass
class TextChunk:
    doc_id: str
    source: str
    corpus: str
    chunk_index: int
    text: str
    page: int | None
    has_redactions: bool
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def chunk_document(
    doc: ParsedDocument,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[TextChunk]:
    """Structure-aware blocks + sentence-boundary token chunks."""
    _ = chunk_size, chunk_overlap  # legacy args; token settings from settings

    chunks: list[TextChunk] = []
    global_index = 0
    doc_metadata = dict(doc.metadata)

    for block in doc.blocks:
        normalized = clean_block_text(block.text, doc.doc_type)
        cleaned, redacted = clean_redactions(normalized)
        if not cleaned.strip():
            continue
        for piece in chunk_text_by_sentences(cleaned):
            if not piece.strip():
                continue
            if count_tokens(piece) < settings.chunk_min_tokens and global_index > 0:
                # Merge tiny tail into previous chunk when possible
                prev = chunks[-1]
                merged = f"{prev.text}\n\n{piece.strip()}"
                if count_tokens(merged) <= settings.chunk_size_tokens * 1.2:
                    prev.text = merged
                    continue
            chunks.append(
                TextChunk(
                    doc_id=doc.doc_id,
                    source=doc.source,
                    corpus=doc.corpus,
                    chunk_index=global_index,
                    text=piece.strip(),
                    page=block.page,
                    has_redactions=redacted,
                    metadata=doc_metadata,
                )
            )
            global_index += 1

    return chunks


def chunks_to_records(chunks: list[TextChunk]) -> list[dict[str, Any]]:
    """Serialize chunks; document metadata only on chunk_index=0 to save JSON space."""
    records: list[dict[str, Any]] = []
    for chunk in chunks:
        record = chunk.to_dict()
        if chunk.chunk_index != 0 and record.get("metadata"):
            record["metadata"] = {}
        records.append(record)
    return records
