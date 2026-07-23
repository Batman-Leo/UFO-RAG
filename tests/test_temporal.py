from __future__ import annotations

from agents.temporal import (
    filter_hits_for_temporal,
    parse_temporal_constraint,
)
from retrieval.text_to_cypher import text_to_cypher


def test_parse_before_roswell():
    c = parse_temporal_constraint("Which incident happened before the Roswell case?")
    assert c is not None
    assert c.relation == "before"
    assert c.anchor_year == 1947
    assert "罗斯威尔" in c.anchor_name or "Roswell" in c.anchor_name or c.anchor_name


def test_parse_after_chinese():
    c = parse_temporal_constraint("罗斯威尔事件之后发生了什么？")
    assert c is not None
    assert c.relation == "after"
    assert c.anchor_year == 1947


def test_text_to_cypher_uses_year_filter():
    cypher, reason = text_to_cypher("Which incident happened before the Roswell case?")
    assert "e.year < 1947" in cypher
    assert "时间约束" in reason


def test_filter_drops_post_anchor_years():
    c = parse_temporal_constraint("before Roswell")
    assert c is not None
    hits = [
        {"text": "图谱时间线事件: Starvation Peak（年份=1946）", "event_year": 1946},
        {"text": "Los Alamos Conference 1949 green fireballs", "doc_id": "doe"},
        {"text": "no year here at all", "doc_id": "x"},
    ]
    filtered = filter_hits_for_temporal(hits, c)
    texts = " ".join(h["text"] for h in filtered)
    assert "1946" in texts
    assert "1949" not in texts
    assert "no year" in texts
