#!/usr/bin/env python3
"""Search Qdrant to verify P0 retrieval."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from retrieval.vector_store import VectorStore  # noqa: E402

console = Console()


def main() -> None:
    parser = argparse.ArgumentParser(description="UFO RAG — 检索验证 (P0)")
    parser.add_argument("query", help="检索查询")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--corpus", choices=["declassified", "opinion"], default=None)
    args = parser.parse_args()

    store = VectorStore()
    total = store.count()
    if total == 0:
        console.print("[yellow]Qdrant 集合为空。请先运行 scripts/ingest.py[/]")
        sys.exit(1)

    console.print(f"集合 [bold]{store.collection}[/] 共 {total} 条")
    results = store.search(args.query, top_k=args.top_k, corpus=args.corpus)

    table = Table(title=f"Query: {args.query}")
    table.add_column("#", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Source")
    table.add_column("Page", justify="right")
    table.add_column("Corpus")
    table.add_column("Excerpt")

    for i, hit in enumerate(results, 1):
        excerpt = hit["text"][:120].replace("\n", " ") + "..."
        page = str(hit["page"]) if hit["page"] is not None else "-"
        table.add_row(
            str(i),
            f"{hit['score']:.4f}",
            hit["source"] or "-",
            page,
            hit["corpus"] or "-",
            excerpt,
        )
    console.print(table)

    if results:
        top = results[0]
        console.print(
            Panel(
                top["text"],
                title=f"Top-1: {top['source']} p.{top['page']}",
                subtitle=f"score={top['score']:.4f}",
            )
        )


if __name__ == "__main__":
    main()
