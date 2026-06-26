from __future__ import annotations

from agents.multimodal_constraints import (
    MultimodalConstraints,
    filter_multimodal_hits,
    merge_constraints,
    parse_multimodal_constraints,
    should_run_multimodal_search,
)
from agents.router import decompose_tasks


def _apollo_hit(mission: str = "Apollo 12") -> dict:
    return {
        "corpus": "multimodal",
        "asset_url": "data/assets/images/nasa-uap-vm1-apollo-12-1969.jpg",
        "mission": mission,
    }


def _composite_hit() -> dict:
    return {
        "corpus": "multimodal",
        "asset_url": "data/assets/images/2024-04-30-composite-sketch.jpg",
        "mission": None,
    }


def test_parse_exclude_apollo_from_negation():
    c = parse_multimodal_constraints("不要展示阿波罗时期图片", None)
    assert "Apollo 12" in c.exclude_missions
    assert "Apollo 17" in c.exclude_missions
    assert not c.suppress_all


def test_parse_suppress_all_images():
    c = parse_multimodal_constraints("不要展示任何图片，只要文字说明", None)
    assert c.suppress_all


def test_filter_apollo_keeps_composite():
    constraints = parse_multimodal_constraints("有没有椭球照片，不要阿波罗的", None)
    hits = [_apollo_hit(), _composite_hit()]
    filtered = filter_multimodal_hits(hits, constraints)
    assert len(filtered) == 1
    assert "composite-sketch" in filtered[0]["asset_url"]


def test_merge_constraints_persists_exclusion():
    prev = parse_multimodal_constraints("不要阿波罗图片", None)
    merged = merge_constraints(prev, parse_multimodal_constraints("那椭球形的呢", None))
    assert "Apollo 12" in merged.exclude_missions


def test_decompose_tasks_skips_multimodal_when_suppressed():
    c = MultimodalConstraints(suppress_all=True)
    tasks = decompose_tasks("有没有官方照片", "multimodal", c)
    assert not any(t["task_type"] == "multimodal_search" for t in tasks)


def test_decompose_tasks_hybrid_with_apollo_exclusion_still_has_text():
    c = parse_multimodal_constraints("雪茄形官方照片，不要阿波罗的", None)
    tasks = decompose_tasks("雪茄形官方照片，不要阿波罗的", "fact_check", c)
    mm = [t for t in tasks if t["task_type"] == "multimodal_search"]
    assert len(mm) == 1
    assert mm[0]["params"].get("exclude_missions")


def test_should_run_multimodal_search():
    assert not should_run_multimodal_search(MultimodalConstraints(suppress_all=True))
    assert should_run_multimodal_search(MultimodalConstraints(exclude_missions={"Apollo 12"}))
