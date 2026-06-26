#!/usr/bin/env python3
"""Re-chunk all corpus sources and rebuild Qdrant index."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.chunker import TextChunk, chunk_document, chunks_to_records  # noqa: E402
from etl.pipeline import process_from_mineru, save_processed_chunks  # noqa: E402
from scripts.ingest_from_mineru import list_mineru_doc_ids  # noqa: E402
from scripts.ingest_text import text_to_doc  # noqa: E402
from retrieval.vector_store import VectorStore  # noqa: E402

console = Console()


def _ingest_markdown(path: Path, *, corpus: str) -> list[TextChunk]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    doc = text_to_doc(path.stem, path.name, text, corpus=corpus)
    return chunk_document(doc)


def rechunk_all() -> tuple[dict[str, int], list[TextChunk]]:
    results: dict[str, int] = {}
    all_chunks: list[TextChunk] = []

    for doc_id in list_mineru_doc_ids():
        try:
            chunks = process_from_mineru(doc_id, corpus="declassified")
            save_processed_chunks(chunks, doc_id)
            results[doc_id] = len(chunks)
            all_chunks.extend(chunks)
        except Exception as exc:
            console.print(f"[red]MinerU fail[/] {doc_id}: {exc}")
            results[doc_id] = -1

    declassified_md = settings.data_raw_dir / "declassified"
    if declassified_md.exists():
        for path in sorted(declassified_md.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            try:
                chunks = _ingest_markdown(path, corpus="declassified")
                save_processed_chunks(chunks, path.stem)
                results[path.stem] = len(chunks)
                all_chunks.extend(chunks)
            except Exception as exc:
                console.print(f"[red]MD fail[/] {path.name}: {exc}")
                results[path.stem] = -1

    opinion_dir = settings.data_raw_dir / "opinion"
    if opinion_dir.exists():
        for path in sorted(opinion_dir.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            try:
                chunks = _ingest_markdown(path, corpus="opinion")
                save_processed_chunks(chunks, path.stem)
                results[path.stem] = len(chunks)
                all_chunks.extend(chunks)
            except Exception as exc:
                console.print(f"[red]Opinion fail[/] {path.name}: {exc}")
                results[path.stem] = -1

    return results, all_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-chunk all sources and rebuild Qdrant")
    parser.add_argument(
        "--no-qdrant",
        action="store_true",
        help="Only rewrite data/processed JSON, skip Qdrant",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Run chunk_stats after reindex",
    )
    args = parser.parse_args()

    results, all_chunks = rechunk_all()
    table = Table(title="Reindex results")
    table.add_column("doc_id")
    table.add_column("chunks", justify="right")
    for doc_id, count in sorted(results.items()):
        table.add_row(doc_id, str(count) if count >= 0 else "FAILED")
    console.print(table)

    total = sum(c for c in results.values() if c >= 0)
    console.print(f"[bold]Total chunks:[/] {total}")

    if not args.no_qdrant and all_chunks:
        store = VectorStore()
        console.print("[yellow]Recreating Qdrant collection…[/]")
        store.recreate_collection()
        batch = 32
        for i in range(0, len(all_chunks), batch):
            store.upsert_chunks(all_chunks[i : i + batch])
        console.print(f"[green]Qdrant upserted[/] {store.count()} points")

    if args.stats:
        import subprocess

        subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "chunk_stats.py")], check=False)


if __name__ == "__main__":
    main()
