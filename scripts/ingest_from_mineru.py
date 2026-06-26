#!/usr/bin/env python3
"""Re-ingest from existing MinerU output (skip MinerU CLI)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.pipeline import ingest_from_mineru  # noqa: E402

console = Console()


def list_mineru_doc_ids() -> list[str]:
    root = settings.mineru_output_dir
    if not root.exists():
        return []
    ids: list[str] = []
    for path in sorted(root.iterdir()):
        if not path.is_dir():
            continue
        doc_id = path.name
        nested = path / doc_id / "auto"
        if nested.exists() and list(nested.glob(f"{doc_id}_content_list.json")):
            ids.append(doc_id)
        elif list(path.rglob(f"{doc_id}_content_list.json")):
            ids.append(doc_id)
        elif list(path.rglob("*.md")):
            ids.append(doc_id)
    return ids


def main() -> None:
    parser = argparse.ArgumentParser(
        description="从已有 MinerU 输出入库（不重新跑 MinerU）"
    )
    parser.add_argument(
        "doc_id",
        nargs="?",
        help="单个 doc_id；省略则处理 mineru_output 下全部",
    )
    parser.add_argument(
        "--corpus",
        choices=["declassified", "opinion"],
        default="declassified",
    )
    parser.add_argument("--list", action="store_true", help="列出可入库的 doc_id")
    parser.add_argument(
        "--no-qdrant",
        action="store_true",
        help="只写 processed JSON，不入 Qdrant（改清洗规则时用）",
    )
    args = parser.parse_args()

    if args.list:
        for doc_id in list_mineru_doc_ids():
            console.print(doc_id)
        return

    doc_ids = [args.doc_id] if args.doc_id else list_mineru_doc_ids()
    if not doc_ids:
        console.print("[yellow]未找到 MinerU 输出[/]")
        sys.exit(1)

    table = Table(title="MinerU 缓存入库")
    table.add_column("doc_id")
    table.add_column("chunks", justify="right")
    table.add_column("status")

    for doc_id in doc_ids:
        try:
            chunks = ingest_from_mineru(
                doc_id,
                corpus=args.corpus,
                upsert=not args.no_qdrant,
            )
            table.add_row(doc_id, str(len(chunks)), "ok")
        except Exception as exc:
            table.add_row(doc_id, "—", f"fail: {exc}")

    console.print(table)


if __name__ == "__main__":
    main()
