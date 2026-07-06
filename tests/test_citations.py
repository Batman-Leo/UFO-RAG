from __future__ import annotations

from rag.citations import format_context_block


def test_format_context_block_includes_multimodal():
    hits = [
        {
            "corpus": "multimodal",
            "title_zh": "2023年9月椭球体UAP合成示意图",
            "agency": "Department of War (FBI Laboratory graphic overlay)",
            "source_corpus": "declassified",
            "text": "青铜色金属椭球体，长约 130–195 英尺，随即瞬间消失。",
        }
    ]
    block = format_context_block(hits)
    assert "椭球体" in block
    assert "官方解密" in block
    assert "Department of War" in block
    assert "[1]" in block
