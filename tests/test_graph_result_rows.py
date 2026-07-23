from __future__ import annotations

from types import SimpleNamespace

from retrieval.graph_store import GraphStore
from retrieval.text_to_cypher import format_graph_results


def test_rows_from_result_uses_header_column_names():
    """FalkorDB headers are [type_code, name]; keys must be names, not codes."""
    store = GraphStore()
    result = SimpleNamespace(
        header=[
            [1, "entity"],
            [1, "rel"],
            [1, "neighbor"],
            [1, "doc_id"],
            [1, "corpus"],
        ],
        result_set=[
            ["艾莎莎尼人", "MENTIONED_IN", None, "aliens", "opinion"],
            ["艾莎莎尼人", "MENTIONED_IN", None, "bashar", "opinion"],
        ],
    )
    rows = store._rows_from_result(result)
    assert rows[0]["entity"] == "艾莎莎尼人"
    assert rows[0]["doc_id"] == "aliens"
    assert rows[0]["corpus"] == "opinion"
    assert rows[1]["doc_id"] == "bashar"

    payload = format_graph_results(rows, "test")
    assert {d["doc_id"] for d in payload["documents"]} == {"aliens", "bashar"}
