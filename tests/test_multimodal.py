from __future__ import annotations

from retrieval.multimodal import (
    _passes_mission_filter,
    _passes_modern_filter,
    _passes_shape_filter,
    _passes_year_filter,
    detect_query_mission,
    detect_query_shapes,
    detect_query_wants_modern,
    detect_query_years,
)


def test_detect_query_shapes_cigar():
    assert "cigar" in detect_query_shapes("有没有雪茄形状的UFO照片")


def test_detect_query_shapes_ellipsoid():
    assert "ellipsoid" in detect_query_shapes("椭圆形的官方图片")


def test_shape_filter_requires_tagged_match():
    payload = {"shapes": ["ellipsoid"]}
    assert _passes_shape_filter(payload, {"ellipsoid"})
    assert not _passes_shape_filter(payload, {"cigar"})


def test_shape_filter_allows_all_when_no_shape_in_query():
    payload = {"shapes": []}
    assert _passes_shape_filter(payload, set())


def test_mission_filter_apollo_12():
    payload = {"mission": "Apollo 12"}
    assert _passes_mission_filter(payload, "Apollo 12")
    assert not _passes_mission_filter(payload, "Apollo 17")


def test_detect_query_mission():
    assert detect_query_mission("阿波罗12官方照片") == "Apollo 12"
    assert detect_query_mission("STS-80 未识别物体照片") == "STS-80"


def test_detect_query_years():
    assert detect_query_years("有没有1996年的官方照片") == {1996}
    assert 2023 in detect_query_years("2023年9月椭球 UAP 图片")


def test_year_filter():
    payload = {"year": 1996, "mission": "STS-80"}
    assert _passes_year_filter(payload, {1996})
    assert not _passes_year_filter(payload, {2023})
    assert _passes_year_filter(payload, set())


def test_detect_query_wants_modern():
    assert detect_query_wants_modern("有没有现代拍的UFO照片？")
    assert detect_query_wants_modern("recent UAP photos")
    assert not detect_query_wants_modern("阿波罗12官方照片")


def test_modern_filter_excludes_apollo():
    apollo = {"mission": "Apollo 12", "year": 1969}
    modern = {"mission": None, "year": 2022}
    assert not _passes_modern_filter(apollo, True)
    assert _passes_modern_filter(modern, True)
    assert _passes_modern_filter(apollo, False)
