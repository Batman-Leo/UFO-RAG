#!/usr/bin/env python3
"""Validate processed chunk JSON quality before / after ingest."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.clean import chunk_quality_issues  # noqa: E402

console = Console()


def load_chunks(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Expected list in {path}")
    return data


def validate_file(path: Path) -> dict:
    chunks = load_chunks(path)
    issue_counts: Counter[str] = Counter()
    pages = [c.get("page") for c in chunks]
    with_page = sum(1 for p in pages if p is not None)
    flagged = 0

    for chunk in chunks:
        issues = chunk_quality_issues(chunk)
        if issues:
            flagged += 1
            issue_counts.update(issues)

    meta = chunks[0].get("metadata", {}) if chunks else {}
    return {
        "file": path.name,
        "chunks": len(chunks),
        "with_page": with_page,
        "flagged": flagged,
        "issues": dict(issue_counts),
        "doc_type": meta.get("doc_type", "—"),
        "subject": (meta.get("subject") or "—")[:60],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate data/processed chunk JSON quality")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(settings.data_processed_dir),
        help="processed JSON file or directory (default: data/processed)",
    )
    parser.add_argument(
        "--fail-on-issues",
        action="store_true",
        help="Exit with code 1 if any chunk has quality issues",
    )
    parser.add_argument(
        "--show-samples",
        type=int,
        default=0,
        metavar="N",
        help="Print up to N flagged chunk previews",
    )
    args = parser.parse_args()
    target = Path(args.path)

    files: list[Path]
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = sorted(p for p in target.glob("*.json") if not p.name.startswith("_"))
    else:
        console.print(f"[red]路径不存在: {target}[/]")
        sys.exit(1)

    if not files:
        console.print(f"[yellow]未找到 JSON: {target}[/]")
        sys.exit(0)

    table = Table(title="Chunk 质量检查")
    table.add_column("文件")
    table.add_column("Chunks", justify="right")
    table.add_column("有页码", justify="right")
    table.add_column("问题块", justify="right")
    table.add_column("类型")
    table.add_column("Subject / 备注")

    total_flagged = 0
    for file_path in files:
        try:
            summary = validate_file(file_path)
        except Exception as exc:
            console.print(f"[red]失败[/] {file_path.name}: {exc}")
            continue
        total_flagged += summary["flagged"]
        issues = ", ".join(f"{k}={v}" for k, v in summary["issues"].items()) or "—"
        table.add_row(
            summary["file"],
            str(summary["chunks"]),
            str(summary["with_page"]),
            str(summary["flagged"]),
            str(summary["doc_type"]),
            summary["subject"] if summary["subject"] != "—" else issues,
        )

        if args.show_samples and summary["flagged"]:
            chunks = load_chunks(file_path)
            shown = 0
            for chunk in chunks:
                issues = chunk_quality_issues(chunk)
                if not issues:
                    continue
                console.print(
                    f"\n[bold]{file_path.name}[/] chunk {chunk.get('chunk_index')} "
                    f"issues={issues} page={chunk.get('page')}"
                )
                console.print(chunk.get("text", "")[:300])
                shown += 1
                if shown >= args.show_samples:
                    break

    console.print(table)
    if args.fail_on_issues and total_flagged > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
