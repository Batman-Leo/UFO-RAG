from __future__ import annotations

from typing import Any

from config.settings import settings
from graph.entities import GRAPH_ENTITIES, SEED_DOCUMENTS, SEED_RELATIONSHIPS
from retrieval.cypher_validator import validate_cypher
from retrieval.text_to_cypher import format_graph_results, text_to_cypher


class GraphStore:
    def __init__(self) -> None:
        self.enabled = settings.graph_enabled
        self._client = None
        self._graph = None

    def _connect(self):
        if self._graph is not None:
            return self._graph
        if not self.enabled:
            raise RuntimeError("Graph store disabled (GRAPH_ENABLED=false)")
        from falkordb import FalkorDB

        self._client = FalkorDB(
            host=settings.falkordb_host,
            port=settings.falkordb_port,
            password=settings.falkordb_password or None,
        )
        self._graph = self._client.select_graph(settings.falkordb_graph_name)
        return self._graph

    def ping(self) -> bool:
        if not self.enabled:
            return False
        try:
            g = self._connect()
            g.query("RETURN 1 AS ok")
            return True
        except Exception:
            self._graph = None
            self._client = None
            return False

    def _rows_from_result(self, result) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if not result.result_set:
            return rows
        keys: list[str] = []
        if result.header:
            for h in result.header[1:]:
                keys.append(h[0] if isinstance(h, (list, tuple)) else str(h))
        for record in result.result_set:
            rows.append(dict(zip(keys, record)))
        return rows

    def query(self, cypher: str, *, timeout_ms: int | None = None) -> list[dict[str, Any]]:
        validate_cypher(cypher)
        g = self._connect()
        timeout = timeout_ms or settings.graph_query_timeout_ms
        result = g.query(cypher, timeout=timeout)
        return self._rows_from_result(result)

    def clear(self) -> None:
        g = self._connect()
        g.delete()

    def seed(self, *, clear: bool = False) -> dict[str, int]:
        if clear:
            self.clear()
        g = self._connect()
        stats = {"nodes": 0, "relationships": 0}

        for ent in GRAPH_ENTITIES:
            label = ent["label"]
            name = ent["name"]
            props = dict(ent.get("props", {}))  # type: ignore[arg-type]
            props["name"] = name
            props_str = ", ".join(f"{k}: ${k}" for k in props)
            g.query(
                f"MERGE (n:{label} {{name: $name}}) SET n += {{{props_str}}}",
                params=props,
            )
            stats["nodes"] += 1

        for doc in SEED_DOCUMENTS:
            g.query(
                """
                MERGE (d:Document {doc_id: $doc_id})
                SET d.title = $title, d.source = $source,
                    d.classification_level = $classification_level
                """,
                params=doc,
            )
            stats["nodes"] += 1

        for rel in SEED_RELATIONSHIPS:
            src, rtype, dst, props = rel
            if src in {d["doc_id"] for d in SEED_DOCUMENTS}:
                g.query(
                    f"""
                    MATCH (a:Document {{doc_id: $src}})
                    MATCH (b {{name: $dst}})
                    MERGE (b)-[r:{rtype}]->(a)
                    SET r += $props
                    """,
                    params={"src": src, "dst": dst, "props": props},
                )
            else:
                g.query(
                    f"""
                    MATCH (a {{name: $src}})
                    MATCH (b {{name: $dst}})
                    MERGE (a)-[r:{rtype}]->(b)
                    SET r += $props
                    """,
                    params={"src": src, "dst": dst, "props": props},
                )
            stats["relationships"] += 1

        g.query(
            """
            MATCH (e:Event {name: 'TIC TAC UFO 遭遇'})
            MATCH (o:Organization {name: 'US Navy'})
            MATCH (d:Document {doc_id: '059uap00011'})
            MERGE (e)-[:MENTIONED_IN {note: 'seed'}]->(d)
            MERGE (o)-[:MENTIONED_IN {note: 'seed'}]->(d)
            """
        )
        stats["relationships"] += 2

        return stats

    def link_document_entity(
        self,
        doc_id: str,
        entity_name: str,
        *,
        page: int | None = None,
        source: str | None = None,
        title: str | None = None,
    ) -> None:
        g = self._connect()
        g.query(
            """
            MERGE (d:Document {doc_id: $doc_id})
            ON CREATE SET d.source = $source, d.title = $title
            WITH d
            MATCH (e {name: $entity_name})
            MERGE (e)-[r:MENTIONED_IN]->(d)
            SET r.page = $page
            """,
            params={
                "doc_id": doc_id,
                "entity_name": entity_name,
                "page": page,
                "source": source or f"{doc_id}.pdf",
                "title": title or doc_id,
            },
        )

    def search(self, query: str) -> dict[str, Any]:
        if not self.enabled:
            return {
                "available": False,
                "reasoning": "GraphRAG 已关闭 (GRAPH_ENABLED=false)",
                "documents": [],
                "paths": [],
                "cypher": "",
            }
        if not self.ping():
            return {
                "available": False,
                "reasoning": "FalkorDB 未连接。请运行 docker compose up -d && python scripts/seed_graph.py",
                "documents": [],
                "paths": [],
                "cypher": "",
            }

        cypher, reasoning = text_to_cypher(query)
        try:
            rows = self.query(cypher)
            payload = format_graph_results(rows, reasoning)
            payload["available"] = True
            payload["cypher"] = cypher
            return payload
        except Exception as exc:
            return {
                "available": False,
                "reasoning": f"图谱查询失败: {exc}",
                "documents": [],
                "paths": [],
                "cypher": cypher,
            }


def graph_search(query: str) -> dict[str, Any]:
    return GraphStore().search(query)
