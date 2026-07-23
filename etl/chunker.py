from __future__ import annotations

from dataclasses import dataclass, asdict, field
from typing import Any

from config.settings import settings
from etl.clean import clean_block_text
from etl.doc_boundary import detect_and_merge_documents
from etl.nlp_chunker import chunk_text_by_sentences, count_tokens
from etl.parser import PageBlock, ParsedDocument
from etl.redact import clean_redactions
from etl.table_chunks import atomic_table_pieces, iter_unit_segments

# Keys kept on every chunk after serialization (not only chunk_index==0).
_CHUNK_META_KEYS = frozenset({"unit_id", "page_end", "is_table"})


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
    """Document-boundary merge → table-aware segments → sentence token chunks."""
    _ = chunk_size, chunk_overlap  # legacy args; token settings from settings

    chunks: list[TextChunk] = []
    global_index = 0
    doc_metadata = dict(doc.metadata)

    units = detect_and_merge_documents(doc.blocks)
    for unit in units:
        # Clean each block in-place copy for this unit
        cleaned_blocks = []
        unit_redacted = False
        for block in unit.blocks:
            normalized = clean_block_text(block.text, doc.doc_type)
            cleaned, redacted = clean_redactions(normalized)
            unit_redacted = unit_redacted or redacted
            if not cleaned.strip():
                continue
            cleaned_blocks.append(
                PageBlock(
                    page=block.page,
                    text=cleaned,
                    block_type=getattr(block, "block_type", "text"),
                )
            )
        if not cleaned_blocks:
            continue

        page_end = unit.page_end
        for kind, content, seg_page in iter_unit_segments(cleaned_blocks):
            page = seg_page if seg_page is not None else unit.page_start
            meta = dict(doc_metadata)
            meta["unit_id"] = unit.unit_id
            if page_end is not None:
                meta["page_end"] = str(page_end)

            if kind == "table":
                meta["is_table"] = "true"
                pieces = atomic_table_pieces(content)
            else:
                pieces = chunk_text_by_sentences(content)

            for piece in pieces:
                if not piece.strip():
                    continue
                if (
                    kind != "table"
                    and count_tokens(piece) < settings.chunk_min_tokens
                    and global_index > 0
                    and chunks
                    and chunks[-1].metadata.get("is_table") != "true"
                    and chunks[-1].metadata.get("unit_id") == unit.unit_id
                ):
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
                        page=page,
                        has_redactions=unit_redacted,
                        metadata=meta,
                    )
                )
                global_index += 1

    return chunks


def chunks_to_records(chunks: list[TextChunk]) -> list[dict[str, Any]]:
    """Serialize chunks; full doc metadata only on chunk_index=0 to save JSON space."""
    records: list[dict[str, Any]] = []
    for chunk in chunks:
        record = chunk.to_dict()
        if chunk.chunk_index != 0 and record.get("metadata"):
            record["metadata"] = {
                k: v
                for k, v in record["metadata"].items()
                if k in _CHUNK_META_KEYS
            }
        records.append(record)
    return records
