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
    assert "来源标签说明" in block


def test_declassified_speculative_text_still_tagged_official():
    """Official memo with personal speculation must NOT be tagged as opinion corpus."""
    hits = [
        {
            "corpus": "declassified",
            "source": "59_214434_sp_16_7.18.1963.pdf",
            "page": 2,
            "text": (
                "In my own mind… tame chemical Martians… "
                "作者以个人观点讨论发现其他智慧种族的可能性。"
            ),
            "doc_id": "59_214434_sp_16_7.18.1963",
        }
    ]
    block = format_context_block(hits)
    assert "(59_214434_sp_16_7.18.1963.pdf p.2) [官方解密]" in block
    assert "禁止称作「观点语料」" in block
    # Speculative wording in the excerpt must not flip the corpus tag
    hit_line = next(line for line in block.splitlines() if "59_214434" in line)
    assert "[官方解密]" in hit_line
    assert "[观点/流派]" not in hit_line


def test_opinion_corpus_still_tagged_opinion():
    hits = [
        {
            "corpus": "opinion",
            "source": "aliens.md",
            "text": "Grey aliens are purported extraterrestrial beings…",
            "doc_id": "aliens",
        }
    ]
    block = format_context_block(hits)
    assert "(aliens.md) [观点/流派]" in block
