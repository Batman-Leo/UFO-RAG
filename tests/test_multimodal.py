from __future__ import annotations

from retrieval.multimodal import (
    _passes_mission_filter,
    _passes_shape_filter,
    detect_query_mission,
    detect_query_shapes,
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
