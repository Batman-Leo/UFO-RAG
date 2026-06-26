from __future__ import annotations

import json
from pathlib import Path

import pytest

from config.settings import settings
from etl.chunker import chunk_document, chunks_to_records
from etl.clean import chunk_quality_issues
from etl.parser import MinerUParser, ParsedDocument, PageBlock


class TestParserContentList:
    def test_find_content_list_by_doc_id(self):
        parser = MinerUParser()
        output_dir = settings.mineru_output_dir / "059uap00011"
        if not output_dir.exists():
            pytest.skip("mineru output not present")
        path = parser._find_content_list(output_dir, "059uap00011")
        assert path is not None
        assert path.name == "059uap00011_content_list.json"

    def test_blocks_from_content_list_have_pages(self):
        parser = MinerUParser()
        json_path = (
            settings.mineru_output_dir
            / "059uap00011"
            / "059uap00011"
            / "auto"
            / "059uap00011_content_list.json"
        )
        if not json_path.exists():
            pytest.skip("content_list not present")
        blocks = parser._blocks_from_content_list(json_path)
        assert blocks
        assert any(b.page is not None for b in blocks)
        assert blocks[0].page == 1


class TestChunkerCable:
    def test_cable_chunks_carry_metadata_and_pages(self):
        doc = ParsedDocument(
            doc_id="059uap00011",
            source="059uap00011.pdf",
            corpus="declassified",
            doc_type="cable",
            metadata={
                "doc_type": "cable",
                "subject": "UFOS OVER GEORGIA",
                "from": "AMEMBASSY MOSCOW",
            },
            blocks=[
                PageBlock(
                    page=1,
                    text=(
                        "PAGE 01 MOSCOW 13169\n"
                        "ACTION 10-00 INFO LOG-00\n"
                        "1. SUMMARY: UFO reports over Georgia were discussed."
                    ),
                )
            ],
        )
        chunks = chunk_document(doc, chunk_size=300, chunk_overlap=20)
        assert chunks
        assert chunks[0].page == 1
        assert chunks[0].metadata.get("subject") == "UFOS OVER GEORGIA"
        assert "ACTION 10-00" not in chunks[0].text
        assert "SUMMARY" in chunks[0].text
        records = chunks_to_records(chunks)
        assert records[0].get("metadata")
        if len(records) > 1:
            assert not records[1].get("metadata")
        assert "cable_noise" not in chunk_quality_issues(chunks[0].to_dict())


def test_validate_processed_sample():
    processed = settings.data_processed_dir / "059uap00011.json"
    if not processed.exists():
        pytest.skip("processed json not present")
    chunks = json.loads(processed.read_text(encoding="utf-8"))
    assert chunks
    assert any(c.get("page") is not None for c in chunks)
