from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.extract_graph_entities import (  # noqa: E402
    event_time_props,
    node_props_for_graph,
)


def test_event_time_props_year_and_date():
    props = event_time_props(
        {
            "name": "Roswell incident",
            "type": "Event",
            "description": "1947 crash recovery near Roswell",
            "date": "1947-07",
            "year": 1947,
        }
    )
    assert props["date"] == "1947-07"
    assert props["year"] == 1947


def test_event_infers_year_from_date():
    props = event_time_props({"type": "Event", "date": "1947"})
    assert props["date"] == "1947"
    assert props["year"] == 1947


def test_non_event_has_no_time_props():
    assert event_time_props({"type": "Person", "date": "1947", "year": 1947}) == {}


def test_node_props_for_graph_includes_event_time():
    props = node_props_for_graph(
        {
            "name": "Roswell incident",
            "type": "Event",
            "description": "crash",
            "year": "1947",
        },
        doc_id="af-roswell",
        corpus="declassified",
    )
    assert props["year"] == 1947
    assert props["source_doc"] == "af-roswell"
    assert "date" not in props
