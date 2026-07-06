#!/usr/bin/env python3
"""Ingest PDFs from data/raw into Qdrant."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.pipeline import ingest_directory, ingest_pdf  # noqa: E402

console = Console()


def main() -> None:
    parser = argparse.ArgumentParser(description="UFO RAG — PDF 入库管道 (P0)")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(settings.data_raw_dir),
        help="PDF 文件或目录路径（默认 data/raw）",
    )
    parser.add_argument(
        "--corpus",
        choices=["declassified", "opinion"],
        default=None,
        help="语料库类型；目录模式下可覆盖自动检测",
    )
    parser.add_argument(
        "--extract-graph",
        action="store_true",
        help="入库后自动运行 LLM 图谱实体抽取（需要 LLM API Key 和 FalkorDB）",
    )
    args = parser.parse_args()
    target = Path(args.path)

    if target.is_file():
        chunks = ingest_pdf(target, corpus=args.corpus)
        console.print(f"完成: {len(chunks)} chunks")
    elif target.is_dir():
        results = ingest_directory(target, corpus=args.corpus)
        table = Table(title="入库结果")
        table.add_column("文件")
        table.add_column("Chunks", justify="right")
        for name, count in results.items():
            status = str(count) if count >= 0 else "FAILED"
            table.add_row(name, status)
        console.print(table)
    else:
        console.print(f"[red]路径不存在: {target}[/]")
        sys.exit(1)

    if args.extract_graph:
        console.print("\n[bold cyan]→ 开始 LLM 图谱实体抽取…[/]")
        import subprocess
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "scripts" / "extract_graph_entities.py")],
            cwd=str(PROJECT_ROOT),
        )
        if result.returncode != 0:
            console.print("[yellow]图谱抽取失败，但向量入库已完成。[/]")


if __name__ == "__main__":
    main()
