from __future__ import annotations

from graph.entities import GRAPH_ENTITIES


def extract_entities_from_text(text: str) -> list[str]:
    """Keyword-based entity extraction for graph linking (P3 MVP)."""
    lower = text.lower()
    found: list[str] = []
    seen: set[str] = set()
    for ent in GRAPH_ENTITIES:
        name = str(ent["name"])
        if name in seen:
            continue
        for alias in (name, *ent["aliases"]):  # type: ignore[arg-type]
            a = str(alias).lower()
            if len(a) < 2:
                continue
            if a in lower or alias in text:
                found.append(name)
                seen.add(name)
                break
    return found


def link_chunks_to_graph(chunks, graph_store) -> int:
    """Create MENTIONED_IN edges from chunk text to graph entities."""
    if not graph_store.ping():
        return 0
    links = 0
    for chunk in chunks:
        entities = extract_entities_from_text(chunk.text)
        for entity_name in entities:
            graph_store.link_document_entity(
                chunk.doc_id,
                entity_name,
                page=chunk.page,
                source=chunk.source,
                title=chunk.doc_id,
            )
            links += 1
    return links
