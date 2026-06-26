from __future__ import annotations

from frontend.components.citation_inline import (
    citation_tooltip,
    inject_citation_superscripts,
)
from rag.answer_guard import strip_image_denial
from rag.text_clean import strip_display_noise


def test_strip_html_table_noise():
    raw = "Hello <tr><td>cell</td></tr> world"
    assert "<" not in strip_display_noise(raw)
    assert "Hello" in strip_display_noise(raw)


def test_strip_display_noise_collapses_whitespace():
    assert strip_display_noise("  foo   bar  ") == "foo bar"


def test_inject_citation_superscripts():
    cites = [{"index": 1, "doc_id": "059uap00011", "page": 3, "source_url": "https://x.pdf"}]
    out = inject_citation_superscripts("见记录[1]所述。", cites)
    assert '<sup class="ufo-cite"' in out
    assert "059uap00011" in out
    assert "p.3" in out


def test_citation_tooltip():
    tip = citation_tooltip({"doc_id": "bashar", "page": 2})
    assert "bashar" in tip
    assert "p.2" in tip


def test_strip_image_denial():
    text = "抱歉，我无法直接显示图片，但可描述如下。根据我的系统设定，我是一个基于文本的RAG问答助手，无法生成图片。"
    cleaned = strip_image_denial(text)
    assert "无法直接显示图片" not in cleaned
    assert "基于文本" not in cleaned
