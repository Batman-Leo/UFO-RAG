from __future__ import annotations

from typing import Any

from agents.temporal import build_temporal_event_cypher, parse_temporal_constraint
from graph.entities import GRAPH_ENTITIES, resolve_entities_in_query


def build_co_mention_cypher(entity_names: list[str]) -> str:
    """Documents linked to ALL listed entities (via MENTIONED_IN or graph paths)."""
    if not entity_names:
        return ""
    if len(entity_names) == 1:
        name = entity_names[0].replace("'", "\\'")
        return f"""
MATCH (e {{name: '{name}'}})
MATCH (e)-[:MENTIONED_IN|INVOLVES|DESCRIBES|RELATED_TO*1..3]-(d:Document)
RETURN DISTINCT d.doc_id AS doc_id, d.title AS title, d.source AS source,
       coalesce(d.corpus, d.classification_level) AS corpus,
       collect(DISTINCT e.name) AS matched_entities
LIMIT 20
""".strip()

    names_literal = ", ".join(f"'{n.replace(chr(39), chr(92)+chr(39))}'" for n in entity_names)
    return f"""
MATCH (e) WHERE e.name IN [{names_literal}]
WITH collect(DISTINCT e) AS entities, count(DISTINCT e) AS needed
WHERE needed = {len(entity_names)}
UNWIND entities AS ent
MATCH (ent)-[:MENTIONED_IN|INVOLVES|DESCRIBES|RELATED_TO*1..3]-(d:Document)
WITH d, collect(DISTINCT ent.name) AS matched, needed
WHERE size(matched) = needed
RETURN DISTINCT d.doc_id AS doc_id, d.title AS title, d.source AS source,
       coalesce(d.corpus, d.classification_level) AS corpus,
       matched AS matched_entities
LIMIT 20
""".strip()


def build_related_cypher(entity_names: list[str]) -> str:
    """Return neighbors and linked documents for matched entities."""
    names_literal = ", ".join(
        f"'{n.replace(chr(39), chr(92)+chr(39))}'" for n in entity_names
    )
    return f"""
MATCH (e) WHERE e.name IN [{names_literal}]
OPTIONAL MATCH (e)-[r]-(n)
OPTIONAL MATCH (d:Document)<-[:MENTIONED_IN|INVOLVES|DESCRIBES|RELATED_TO*1..2]-(e)
RETURN e.name AS entity, type(r) AS rel, n.name AS neighbor,
       e.corpus AS entity_corpus,
       d.doc_id AS doc_id, d.title AS title, d.source AS source,
       coalesce(d.corpus, d.classification_level) AS corpus
LIMIT 40
""".strip()


def text_to_cypher(query: str) -> tuple[str, str]:
    """
    Rule-based Text-to-Cypher (P3 MVP).
    Returns (cypher, reasoning).
    """
    temporal = parse_temporal_constraint(query)
    if temporal is not None:
        return (
            build_temporal_event_cypher(temporal),
            f"时间约束查询：{temporal.relation} {temporal.anchor_name}({temporal.anchor_year})",
        )

    entities = resolve_entities_in_query(query)
    names = [e["name"] for e in entities]

    co_mention_hints = ("哪些", "同时", "都提到", "共同", "关联", "哪些文件", "哪些解密")
    lower = query.lower()
    wants_co_mention = any(h in query or h in lower for h in co_mention_hints)

    if len(names) >= 2 and wants_co_mention:
        return (
            build_co_mention_cypher(names),
            f"共现查询：{', '.join(names)}",
        )
    if names:
        return (
            build_related_cypher(names),
            f"关联查询：{', '.join(names)}",
        )

    # Fallback: scan registry labels mentioned loosely
    fallback_names: list[str] = []
    for ent in GRAPH_ENTITIES:
        for alias in (ent["name"], *ent["aliases"]):  # type: ignore[arg-type]
            if str(alias).lower() in lower:
                fallback_names.append(str(ent["name"]))
                break
    if fallback_names:
        return build_related_cypher(list(dict.fromkeys(fallback_names))), "关键词回退关联查询"

    return (
        "MATCH (d:Document) RETURN d.doc_id AS doc_id, d.title AS title, d.source AS source LIMIT 5",
        "未识别实体，返回种子文档列表",
    )


def format_graph_results(rows: list[dict[str, Any]], reasoning: str) -> dict[str, Any]:
    documents: list[dict[str, Any]] = []
    paths: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    seen_docs: set[str] = set()
    seen_events: set[str] = set()

    for row in rows:
        doc_id = row.get("doc_id")
        if doc_id and doc_id not in seen_docs:
            seen_docs.add(str(doc_id))
            documents.append(
                {
                    "doc_id": doc_id,
                    "title": row.get("title"),
                    "source": row.get("source"),
                    "corpus": row.get("corpus"),
                    "classification_level": row.get("corpus"),
                    "matched_entities": row.get("matched_entities"),
                }
            )
        entity = row.get("entity")
        event_year = row.get("event_year")
        if entity and event_year is not None and str(entity) not in seen_events:
            seen_events.add(str(entity))
            events.append(
                {
                    "name": entity,
                    "year": event_year,
                    "date": row.get("event_date"),
                    "corpus": row.get("entity_corpus") or row.get("corpus"),
                    "doc_id": doc_id,
                    "title": row.get("title"),
                    "source": row.get("source"),
                }
            )
        neighbor = row.get("neighbor")
        rel = row.get("rel")
        if entity and (neighbor or rel):
            paths.append({"from": entity, "rel": rel, "to": neighbor})

    return {
        "reasoning": reasoning,
        "documents": documents,
        "paths": paths,
        "events": events,
        "document_count": len(documents),
        "event_count": len(events),
    }
