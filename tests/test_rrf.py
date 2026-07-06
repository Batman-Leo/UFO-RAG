from __future__ import annotations

from retrieval.rrf import reciprocal_rank_fusion


def _key(x: dict) -> str:
    return x["id"]


def test_rrf_merges_two_lists_with_overlap():
    list_a = [{"id": "a", "score": 0.9}, {"id": "b", "score": 0.8}, {"id": "c", "score": 0.7}]
    list_b = [{"id": "b", "score": 0.95}, {"id": "d", "score": 0.6}, {"id": "e", "score": 0.5}]
    merged = reciprocal_rank_fusion([list_a, list_b], top_k=4, key_fn=_key)
    ids = [x["id"] for x in merged]
    assert len(ids) == 4
    assert "b" in ids
    assert ids.index("b") < ids.index("c")


def test_rrf_single_list_dedupes():
    items = [{"id": "x"}, {"id": "x"}, {"id": "y"}]
    out = reciprocal_rank_fusion([items], top_k=2, key_fn=_key)
    assert len(out) == 2
    assert out[0]["id"] == "x"
