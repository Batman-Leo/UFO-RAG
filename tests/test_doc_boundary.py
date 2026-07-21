from __future__ import annotations

from etl.chunker import chunk_document, chunks_to_records
from etl.doc_boundary import detect_and_merge_documents, is_document_start
from etl.parser import PageBlock, ParsedDocument
from etl.table_chunks import atomic_table_pieces, split_text_and_tables


class TestDocumentBoundary:
    def test_cable_page01_and_page02_same_unit(self):
        blocks = [
            PageBlock(page=1, text="PAGE 01 MOSCOW 13169\nMRN: 01MOSCOW13169\nSummary of Georgia UFOs."),
            PageBlock(page=2, text="PAGE 02 MOSCOW 13169\nContinuation of the same cable body."),
        ]
        units = detect_and_merge_documents(blocks)
        assert len(units) == 1
        assert units[0].page_start == 1
        assert units[0].page_end == 2
        assert "PAGE 01" in units[0].text
        assert "PAGE 02" in units[0].text

    def test_new_cable_page01_starts_second_unit(self):
        blocks = [
            PageBlock(page=1, text="PAGE 01 MOSCOW 13169\nFirst cable."),
            PageBlock(page=2, text="PAGE 02 MOSCOW 13169\nStill first cable."),
            PageBlock(page=3, text="PAGE 01 TBILISI 00421\nMRN: 01TBILISI00421\nSecond cable."),
        ]
        units = detect_and_merge_documents(blocks)
        assert len(units) == 2
        assert units[0].page_end == 2
        assert units[1].page_start == 3

    def test_memorandum_starts_new_unit(self):
        blocks = [
            PageBlock(page=1, text="FEDERAL BUREAU OF INVESTIGATION\nCover sheet only."),
            PageBlock(
                page=2,
                text=(
                    "OPTIONAL FORM NO. 10\n"
                    "UNITED STATES GOVERNMENT\n"
                    "Memorandum\n"
                    "TO: SAC, CHICAGO\n"
                    "FROM: SA LEONARD\n"
                    "SUBJECT: UFO - MISCELLANEOUS\n"
                    "Witness called about a flash of light."
                ),
            ),
            PageBlock(
                page=3,
                text="Dear Mr. Bryant:\nThis acknowledges your letter regarding UFO reports.",
            ),
        ]
        units = detect_and_merge_documents(blocks)
        assert len(units) == 3
        assert is_document_start(blocks[1].text) is True
        assert is_document_start(blocks[2].text) is True

    def test_no_interior_boundary_single_unit(self):
        blocks = [
            PageBlock(page=1, text="Conference on Aerial Phenomena opened at 1300."),
            PageBlock(page=2, text="Dr. Teller discussed observations of lights."),
            PageBlock(page=3, text="The meeting adjourned after review of reports."),
        ]
        units = detect_and_merge_documents(blocks)
        assert len(units) == 1
        assert units[0].page_start == 1
        assert units[0].page_end == 3


class TestTableAware:
    def test_markdown_table_split(self):
        text = (
            "Intro paragraph about sightings.\n\n"
            "| Date | Place |\n"
            "| --- | --- |\n"
            "| 1947 | Roswell |\n"
            "| 1949 | Los Alamos |\n\n"
            "Closing sentence follows the table."
        )
        segs = split_text_and_tables(text)
        kinds = [k for k, _ in segs]
        assert kinds == ["text", "table", "text"]
        assert "Roswell" in segs[1][1]

    def test_atomic_table_under_budget(self):
        table = "| A | B |\n| --- | --- |\n| 1 | 2 |"
        assert atomic_table_pieces(table) == [table]

    def test_chunk_document_keeps_table_atomic(self):
        doc = ParsedDocument(
            doc_id="table_doc",
            source="table.pdf",
            corpus="declassified",
            blocks=[
                PageBlock(page=1, text="Sighting summary before the roster."),
                PageBlock(
                    page=1,
                    text="| Name | Role |\n| --- | --- |\n| Teller | Scientist |\n| Bradbury | Director |",
                    block_type="table",
                ),
                PageBlock(page=2, text="Minutes continue after the roster table."),
            ],
        )
        chunks = chunk_document(doc)
        assert chunks
        table_chunks = [c for c in chunks if c.metadata.get("is_table") == "true"]
        assert len(table_chunks) == 1
        assert "Teller" in table_chunks[0].text
        assert table_chunks[0].metadata.get("unit_id")
        records = chunks_to_records(chunks)
        # Non-zero chunks keep structural meta only
        if len(records) > 1:
            assert "unit_id" in records[1]["metadata"]


class TestChunkerCrossPage:
    def test_cross_page_merge_before_sentence_chunk(self):
        # Two short pages of one report → one unit; sentence chunk may still be 1 chunk
        page1 = "The Los Alamos conference reviewed aerial phenomena reports from nearby bases. "
        page2 = "Participants included Army, FBI, and laboratory scientists who compared notes."
        doc = ParsedDocument(
            doc_id="doe_d004",
            source="doe.pdf",
            corpus="declassified",
            blocks=[
                PageBlock(page=1, text=page1),
                PageBlock(page=2, text=page2),
            ],
        )
        chunks = chunk_document(doc)
        assert chunks
        assert all(c.metadata.get("unit_id") == "u0000" for c in chunks)
        joined = " ".join(c.text for c in chunks)
        assert "Los Alamos" in joined
        assert "FBI" in joined
