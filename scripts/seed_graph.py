#!/usr/bin/env python3
"""Seed FalkorDB knowledge graph with UFO entities."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from retrieval.graph_store import GraphStore  # noqa: E402

console = Console()


def main() -> None:
    parser = argparse.ArgumentParser(description="UFO RAG — 种子图谱导入 (P3)")
    parser.add_argument(
        "--clear",
        action="store_true",
        help="清空现有图谱后重新导入",
    )
    args = parser.parse_args()

    store = GraphStore()
    if not store.ping():
        console.print(
            "[red]无法连接 FalkorDB。[/] 请先运行: docker compose up -d"
        )
        sys.exit(1)

    stats = store.seed(clear=args.clear)
    console.print(f"[green]种子图谱导入完成[/] nodes≈{stats['nodes']}, rels≈{stats['relationships']}")


if __name__ == "__main__":
    main()
