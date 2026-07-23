#!/usr/bin/env python3
"""Extract entities and relationships from processed corpus chunks via LLM.

Reads from data/processed/*.json (already chunked), calls the LLM to extract
named entities and their relationships, then MERGEs everything into FalkorDB.
Existing hand-seeded nodes are preserved (MERGE is idempotent).

Usage:
    # First time (or after adding new PDFs):
    python scripts/extract_graph_entities.py

    # Only re-process a specific document:
    python scripts/extract_graph_entities.py --doc-id dow-uap-d50-email-correspondence-indopacom-april-2025

    # Include opinion corpus (bashar/aliens) — noisy, disabled by default:
    python scripts/extract_graph_entities.py --corpus all

    # Preview extraction without writing to FalkorDB:
    python scripts/extract_graph_entities.py --dry-run

    # Re-process all docs, ignoring saved progress:
    python scripts/extract_graph_entities.py --force

Prerequisites:
    docker compose up -d falkordb
    python scripts/seed_graph.py          # seeds base nodes first
    DEEPSEEK_API_KEY or OPENAI_API_KEY    # in .env
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import settings  # noqa: E402

# ---------------------------------------------------------------------------
# UAP-domain schema — controls what the LLM is allowed to extract
# ---------------------------------------------------------------------------

ALLOWED_NODES = ["Event", "Organization", "Person", "Location", "Craft"]

ALLOWED_RELATIONSHIPS = [
    "MENTIONED_IN",
    "OCCURRED_AT",
    "REPORTED_BY",
    "INVESTIGATED_BY",
    "INVOLVED",
    "RELATED_TO",
]

SYSTEM_PROMPT = f"""You are an expert information extraction assistant for UAP (Unidentified Aerial Phenomena) declassified government documents.

Extract named entities and relationships from the provided text.

ENTITY TYPES (use only these):
- Event: specific UAP incidents, sightings, congressional hearings, military encounters.
  When the source states when it happened, set date and/or year (e.g. Roswell → year 1947, date "1947-07").
- Organization: government agencies (FBI, NASA, DoD, DoS, AARO, US Navy, Air Force), offices, task forces
- Person: officials, witnesses, scientists, pilots (use English names as written in source)
- Location: countries, cities, regions, airspace zones (e.g. Georgia, Kazakhstan, Western US)
- Craft: specific UAP craft descriptions (e.g. ellipsoid bronze object, orange orbs, disc-shaped craft)

RELATIONSHIP TYPES (use only these):
{chr(10).join(f'- {r}' for r in ALLOWED_RELATIONSHIPS)}

Rules:
- Only extract entities clearly stated in the text — do NOT hallucinate.
- For entity names, preserve original spelling from the text (English or Chinese).
- Keep entity names concise (max 8 words).
- Skip generic terms like "UFO", "UAP", "document", "report".
- Each entity must be from {ALLOWED_NODES}.
- For Event nodes only: include "date" (string, e.g. "1947", "1947-07", "2023-09") and/or "year" (integer)
  when explicitly stated or conventionally established in the text. Omit date/year if unknown — do not guess.

Respond ONLY with valid JSON in this exact format:
{{
  "nodes": [
    {{"name": "entity name", "type": "EntityType", "description": "one-line description", "date": "1947-07", "year": 1947}}
  ],
  "relationships": [
    {{"source": "entity A name", "target": "entity B name", "type": "RELATIONSHIP_TYPE"}}
  ]
}}
Note: "date" and "year" are optional and should appear only on Event nodes when known."""

# ---------------------------------------------------------------------------
# Corpus loading
# ---------------------------------------------------------------------------

SKIP_FILES = {"_chunk_stats_declassified.json"}
OPINION_DOC_IDS = {"aliens", "bashar"}


def corpus_for_doc(doc_id: str) -> str:
    """Per-document corpus label — never the CLI filter string 'all'."""
    return "opinion" if doc_id in OPINION_DOC_IDS else "declassified"


def load_chunks(
    corpus_filter: str = "declassified",
    doc_id_filter: str | None = None,
) -> dict[str, list[dict]]:
    """Return {doc_id: [chunk, ...]} grouped by document."""
    by_doc: dict[str, list[dict]] = {}
    for path in sorted(settings.data_processed_dir.glob("*.json")):
        if path.name in SKIP_FILES:
            continue
        try:
            records: list[dict] = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue

        for rec in records:
            if not isinstance(rec, dict) or not rec.get("text", "").strip():
                continue
            doc_id = rec.get("doc_id", path.stem)

            if corpus_filter == "declassified" and doc_id in OPINION_DOC_IDS:
                continue
            if corpus_filter == "opinion" and doc_id not in OPINION_DOC_IDS:
                continue
            if doc_id_filter and doc_id != doc_id_filter:
                continue

            by_doc.setdefault(doc_id, []).append(rec)

    return by_doc


# ---------------------------------------------------------------------------
# State persistence (skip already-processed docs)
# ---------------------------------------------------------------------------

STATE_FILE = settings.data_processed_dir / ".graph_extract_state.json"


def load_state() -> dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"processed_doc_ids": []}


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

def _build_llm():
    from langchain_openai import ChatOpenAI

    if not settings.llm_api_key:
        raise EnvironmentError(
            "No LLM API key found. Set DEEPSEEK_API_KEY or OPENAI_API_KEY in .env"
        )
    kwargs: dict[str, Any] = {
        "model": settings.llm_model,
        "api_key": settings.llm_api_key,
        "temperature": 0.0,
    }
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return ChatOpenAI(**kwargs)


def _extract_from_text(llm, text: str) -> tuple[list[dict], list[dict]]:
    """Call LLM and return (nodes, relationships) lists."""
    from langchain_core.messages import HumanMessage, SystemMessage

    try:
        response = llm.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=f"Extract entities from this text:\n\n{text[:4000]}"),
            ]
        )
        raw = response.content.strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        nodes = data.get("nodes", [])
        rels = data.get("relationships", [])
        return nodes, rels
    except Exception as exc:
        print(f"    [WARN] LLM extraction failed: {exc}")
        return [], []


# ---------------------------------------------------------------------------
# Main extraction loop
# ---------------------------------------------------------------------------

def _chunks_to_text(chunks: list[dict], max_chars: int = 3500) -> str:
    parts: list[str] = []
    total = 0
    for chunk in chunks:
        text = chunk.get("text", "").strip()
        if total + len(text) > max_chars:
            break
        parts.append(text)
        total += len(text)
    return "\n\n---\n\n".join(parts)


_YEAR_RE = re.compile(r"(?:19|20)\d{2}")


def event_time_props(node: dict[str, Any]) -> dict[str, Any]:
    """Pull date/year from an Event extraction dict; infer year from date when needed."""
    if str(node.get("type", "")).strip() != "Event":
        return {}
    out: dict[str, Any] = {}
    date_raw = node.get("date")
    if date_raw is not None and str(date_raw).strip():
        out["date"] = str(date_raw).strip()
    year_raw = node.get("year")
    if year_raw is not None and str(year_raw).strip():
        year_str = str(year_raw).strip()
        match = _YEAR_RE.search(year_str)
        if match:
            out["year"] = int(match.group(0))
        else:
            try:
                out["year"] = int(float(year_str))
            except ValueError:
                pass
    if "year" not in out and "date" in out:
        match = _YEAR_RE.search(out["date"])
        if match:
            out["year"] = int(match.group(0))
    return out


def node_props_for_graph(
    node: dict[str, Any],
    *,
    doc_id: str,
    corpus: str,
) -> dict[str, Any]:
    """Build FalkorDB props for an extracted node (includes Event date/year when present)."""
    props: dict[str, Any] = {
        "description": node.get("description", "") or "",
        "source_doc": doc_id,
        "corpus": corpus,
    }
    props.update(event_time_props(node))
    return props


def extract_and_write(
    *,
    corpus: str = "declassified",
    doc_id_filter: str | None = None,
    dry_run: bool = False,
    force: bool = False,
    batch_size: int = 4,
) -> dict[str, int]:
    """Run full extraction pipeline. Returns aggregate stats."""
    state = load_state()
    processed_ids: set[str] = set(state.get("processed_doc_ids", []))

    by_doc = load_chunks(corpus_filter=corpus, doc_id_filter=doc_id_filter)
    if not by_doc:
        print("No chunks found matching filters.")
        return {"nodes": 0, "relationships": 0, "docs": 0}

    llm = _build_llm()

    graph = None
    if not dry_run:
        from retrieval.graph_store import GraphStore
        graph = GraphStore()
        if not graph.ping():
            print(
                "ERROR: FalkorDB is not reachable. "
                "Run: docker compose up -d falkordb && python scripts/seed_graph.py"
            )
            sys.exit(1)

    total = {"nodes": 0, "relationships": 0, "docs": 0, "skipped": 0}

    docs = sorted(by_doc.keys())
    for doc_id in docs:
        if not force and doc_id in processed_ids:
            print(f"  SKIP {doc_id} (already processed; use --force to redo)")
            total["skipped"] += 1
            continue

        chunks = by_doc[doc_id]
        doc_corpus = corpus_for_doc(doc_id)
        print(f"\n[{doc_id}] ({doc_corpus}) {len(chunks)} chunks →", end=" ", flush=True)

        # Process in batches of `batch_size` chunks at a time
        doc_nodes: list[dict] = []
        doc_rels: list[dict] = []

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            text = _chunks_to_text(batch)
            nodes_raw, rels_raw = _extract_from_text(llm, text)
            doc_nodes.extend(nodes_raw)
            doc_rels.extend(rels_raw)
            time.sleep(0.3)  # gentle rate limiting

        # Deduplicate nodes by name
        seen: set[str] = set()
        unique_nodes: list[dict] = []
        for n in doc_nodes:
            name = str(n.get("name", "")).strip()
            if name and name not in seen:
                seen.add(name)
                unique_nodes.append(n)

        print(f"{len(unique_nodes)} nodes, {len(doc_rels)} relationships", end="")

        if dry_run:
            for n in unique_nodes[:5]:
                when = event_time_props(n)
                when_s = (
                    f" [{when.get('date') or when.get('year')}]" if when else ""
                )
                print(
                    f"\n    {n.get('type','?')}:{n.get('name','?')}{when_s}"
                    f" — {n.get('description','')[:60]}"
                )
            if len(unique_nodes) > 5:
                print(f"    … (+{len(unique_nodes)-5} more)")
        else:
            # Convert to graph_store format and write
            gs_nodes = [
                {
                    "name": n["name"],
                    "label": n.get("type", "Entity"),
                    "props": node_props_for_graph(
                        n, doc_id=doc_id, corpus=doc_corpus
                    ),
                }
                for n in unique_nodes
            ]
            gs_rels = [
                {
                    "src": r.get("source", ""),
                    "rel": r.get("type", "RELATED_TO"),
                    "dst": r.get("target", ""),
                    "props": {"source_doc": doc_id, "corpus": doc_corpus},
                }
                for r in doc_rels
                if r.get("source") and r.get("target")
            ]
            # Also link all extracted entities back to the document
            for n in unique_nodes:
                gs_rels.append(
                    {
                        "src": n["name"],
                        "rel": "MENTIONED_IN",
                        "dst": doc_id,
                        "props": {
                            "source": "llm_extracted",
                            "corpus": doc_corpus,
                        },
                    }
                )
            # Ensure the Document node exists with corpus tag
            assert graph is not None
            graph._connect().query(
                """
                MERGE (d:Document {doc_id: $doc_id})
                SET d.source = $source,
                    d.classification_level = $corpus,
                    d.corpus = $corpus
                """,
                params={
                    "doc_id": doc_id,
                    "source": f"{doc_id}.md" if doc_corpus == "opinion" else f"{doc_id}.pdf",
                    "corpus": doc_corpus,
                },
            )

            written = graph.merge_extracted_entities(gs_nodes, gs_rels)
            total["nodes"] += written["nodes"]
            total["relationships"] += written["relationships"]
            print(f"  → wrote {written['nodes']}N / {written['relationships']}R")

            processed_ids.add(doc_id)
            save_state({"processed_doc_ids": sorted(processed_ids)})

        total["docs"] += 1

    return total


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="LLM entity extraction → FalkorDB")
    parser.add_argument(
        "--corpus",
        choices=["declassified", "opinion", "all"],
        default="declassified",
        help="Which corpus to process (default: declassified only)",
    )
    parser.add_argument(
        "--doc-id",
        default=None,
        help="Process only this specific document ID",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print extracted entities without writing to FalkorDB",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-process already-processed documents",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=4,
        help="Number of chunks to feed to LLM per call (default: 4)",
    )
    args = parser.parse_args()

    mode = "DRY RUN" if args.dry_run else "WRITE"
    print(f"=== Graph Entity Extraction [{mode}] ===")
    print(f"Corpus: {args.corpus} | Force: {args.force}")
    if not args.dry_run:
        print("FalkorDB target:", f"{settings.falkordb_host}:{settings.falkordb_port}/{settings.falkordb_graph_name}")

    stats = extract_and_write(
        corpus=args.corpus,
        doc_id_filter=args.doc_id,
        dry_run=args.dry_run,
        force=args.force,
        batch_size=args.batch_size,
    )

    print(f"\n{'='*40}")
    print(f"Documents processed : {stats['docs']}")
    if stats.get("skipped"):
        print(f"Documents skipped   : {stats['skipped']} (already done; use --force to redo)")
    if not args.dry_run:
        print(f"Nodes written       : {stats['nodes']}")
        print(f"Relationships written: {stats['relationships']}")
        print("\nDone. Run `python scripts/seed_graph.py` if you want to re-seed from scratch.")
    else:
        print("\n[dry-run] Nothing written to FalkorDB.")


if __name__ == "__main__":
    main()
