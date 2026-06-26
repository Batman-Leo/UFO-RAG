from __future__ import annotations

import pytest

from etl.chunker import chunk_document
from etl.nlp_chunker import chunk_text_by_sentences, count_tokens, split_markdown_into_blocks, split_sentences
from etl.parser import ParsedDocument, PageBlock
from etl.redact import clean_redactions, has_redactions


class TestRedact:
    def test_black_blocks_replaced(self):
        text = "Transported to ████ for analysis."
        cleaned, found = clean_redactions(text)
        assert found is True
        assert "[REDACTED]" in cleaned
        assert "█" not in cleaned

    def test_clean_text_unchanged(self):
        text = "Roswell incident occurred in 1947."
        cleaned, found = clean_redactions(text)
        assert found is False
        assert cleaned == text

    def test_has_redactions_detects_classified(self):
        assert has_redactions("This is CLASSIFIED material")


class TestNlpChunker:
    def test_split_sentences_english(self):
        sents = split_sentences("First sentence. Second sentence!")
        assert len(sents) >= 2

    def test_chunk_respects_sentence_boundaries(self):
        text = "\n".join([f"Sentence number {i} has enough words." for i in range(40)])
        chunks = chunk_text_by_sentences(
            text,
            chunk_size_tokens=80,
            chunk_overlap_tokens=10,
            length_function=lambda s: len(s.split()),
        )
        assert len(chunks) >= 2
        for ch in chunks:
            assert ch.endswith(".")

    def test_markdown_header_blocks(self):
        md = "# Title\n\nPara one.\n\n## Section\n\nPara two."
        blocks = split_markdown_into_blocks(md)
        assert len(blocks) >= 2

    def test_count_tokens_positive(self):
        assert count_tokens("hello world") >= 2


class TestChunker:
    def test_chunk_document_preserves_metadata(self):
        doc = ParsedDocument(
            doc_id="test_doc",
            source="test.pdf",
            corpus="declassified",
            blocks=[
                PageBlock(
                    page=12,
                    text="The object was transported to [REDACTED] for analysis. " * 20,
                )
            ],
        )
        chunks = chunk_document(doc)
        assert len(chunks) >= 1
        assert chunks[0].doc_id == "test_doc"
        assert chunks[0].source == "test.pdf"
        assert chunks[0].corpus == "declassified"
        assert chunks[0].page == 12
        assert chunks[0].has_redactions is True

    def test_empty_blocks_yield_no_chunks(self):
        doc = ParsedDocument(
            doc_id="empty",
            source="empty.pdf",
            corpus="declassified",
            blocks=[PageBlock(page=1, text="   ")],
        )
        assert chunk_document(doc) == []

    def test_short_markdown_single_or_few_chunks(self):
        doc = ParsedDocument(
            doc_id="af-roswell-report-web",
            source="af-roswell-report-web.md",
            corpus="declassified",
            blocks=[
                PageBlock(
                    page=None,
                    text="The Air Force concluded MOGUL balloon debris was recovered. "
                    "Aliens were test dummies.",
                )
            ],
        )
        chunks = chunk_document(doc)
        assert 1 <= len(chunks) <= 3
