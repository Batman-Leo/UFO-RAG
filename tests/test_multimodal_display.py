from __future__ import annotations

from frontend.components.multimodal_display import (
    format_multimodal_pair_markdown,
    has_multimodal_hits,
    is_multimodal_image_hit,
    is_pure_multimodal,
    multimodal_intro,
    should_show_multimodal_block,
    split_hits,
)
from rag.source_links import official_pdf_url, resolve_hit_source_url


def test_official_pdf_url():
    url = official_pdf_url("59_214434_sp_16_7.18.1963")
    assert url == "https://www.war.gov/medialink/ufo/release_1/59_214434_sp_16_7.18.1963.pdf"


def test_resolve_image_source_url_composite():
    hit = {
        "corpus": "multimodal",
        "asset_url": "data/assets/images/2024-04-30-composite-sketch.jpg",
        "source_pdf": "western_us_event_slides_5.08.2026",
    }
    url = resolve_hit_source_url(hit)
    assert url == (
        "https://www.war.gov/UFO/?search=bronze#FBI-September-2023-Sighting-Composite-Sketch"
    )


def test_resolve_image_source_url_colorado_springs():
    hit = {
        "corpus": "multimodal",
        "asset_url": (
            "data/assets/images/"
            "FBI-UAP-D003_Digital-Rendering_Unresolved-UAP-Report_ColoradoSprings_2022.jpeg"
        ),
        "source_pdf": "FBI-UAP-D002_FD-1057_Unresolved-UAP-Report_ColoradoSprings_2022",
    }
    url = resolve_hit_source_url(hit)
    assert url == (
        "https://www.war.gov/ufo/#FBI-UAP-D003-Digital-Rendering-Unresolved-UAP-Report-Colorado-Springs-2022"
    )


def test_split_hits():
    hits = [
        {"corpus": "declassified"},
        {"corpus": "multimodal", "asset_url": "data/assets/images/foo.jpg"},
        {"corpus": "multimodal", "doc_id": "inventory_multimodal", "text": "清单"},
    ]
    text, mm = split_hits(hits)
    assert len(text) == 2
    assert len(mm) == 1
    assert has_multimodal_hits(hits)
    assert not is_multimodal_image_hit(hits[2])
    assert not is_pure_multimodal(hits, "hybrid")


def test_should_show_multimodal_block_respects_suppress_all():
    hits = [{"corpus": "multimodal", "asset_url": "data/assets/images/foo.jpg"}]
    from agents.multimodal_constraints import MultimodalConstraints

    constraints = MultimodalConstraints(suppress_all=True)
    assert not should_show_multimodal_block(hits, "multimodal", "照片", constraints)


def test_should_show_multimodal_block_skips_fact_check_without_image_query():
    hits = [{"corpus": "multimodal", "asset_url": "data/assets/images/foo.jpg"}]
    assert not should_show_multimodal_block(hits, "fact_check", "阿波罗17说了什么")
    assert should_show_multimodal_block(hits, "multimodal", "阿波罗17说了什么")
    assert should_show_multimodal_block(hits, "fact_check", "有没有雪茄形照片")


def test_multimodal_intro_empty():
    text = multimodal_intro("雪茄形照片", [])
    assert "未在" in text


def test_pair_markdown_has_link():
    md = format_multimodal_pair_markdown(
        {
            "index": 1,
            "title_zh": "测试图",
            "badge": "🟢",
            "description_zh": "说明文字",
            "source_url": "https://www.war.gov/medialink/ufo/release_1/foo.pdf",
        }
    )
    assert "war.gov" in md
    assert "说明文字" in md
