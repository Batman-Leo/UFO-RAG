#!/usr/bin/env python3
"""Per-document chunk quality statistics for data/processed JSON."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.clean import (  # noqa: E402
    alpha_char_count,
    is_empty_chunk,
    is_layout_noise_chunk,
    is_mostly_boilerplate,
    normalized_chunk_text,
)

console = Console()


@dataclass
class DocStats:
    doc_id: str
    corpus: str
    chunks: int
    avg_len: float
    avg_alpha: float
    with_page: int
    empty_rate: float
    dup_rate: float
    cable_noise: int
    layout_noise: int
    noise_rate: float
    doc_type: str

    @property
    def page_rate(self) -> float:
        return self.with_page / self.chunks if self.chunks else 0.0


def analyze_doc(path: Path) -> DocStats:
    records: list[dict] = json.loads(path.read_text(encoding="utf-8"))
    if not records:
        return DocStats(
            doc_id=path.stem,
            corpus="—",
            chunks=0,
            avg_len=0.0,
            avg_alpha=0.0,
            with_page=0,
            empty_rate=0.0,
            dup_rate=0.0,
            cable_noise=0,
            layout_noise=0,
            noise_rate=0.0,
            doc_type="—",
        )

    texts = [str(r.get("text", "")) for r in records]
    lengths = [len(t) for t in texts]
    alphas = [alpha_char_count(t) for t in texts]
    empty_n = sum(1 for t in texts if is_empty_chunk(t))
    cable_n = sum(1 for t in texts if is_mostly_boilerplate(t))
    layout_n = sum(1 for t in texts if is_layout_noise_chunk(t))
    with_page = sum(1 for r in records if r.get("page") is not None)

    seen: set[str] = set()
    dup_n = 0
    for t in texts:
        key = normalized_chunk_text(t)
        if not key:
            dup_n += 1
            continue
        if key in seen:
            dup_n += 1
        else:
            seen.add(key)

    meta = records[0].get("metadata") or {}
    return DocStats(
        doc_id=str(records[0].get("doc_id", path.stem)),
        corpus=str(records[0].get("corpus", "—")),
        chunks=len(records),
        avg_len=sum(lengths) / len(lengths),
        avg_alpha=sum(alphas) / len(alphas),
        with_page=with_page,
        empty_rate=empty_n / len(records),
        dup_rate=dup_n / len(records),
        cable_noise=cable_n,
        layout_noise=layout_n,
        noise_rate=layout_n / len(records),
        doc_type=str(meta.get("doc_type", "—")),
    )


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk statistics per processed document")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(settings.data_processed_dir),
        help="processed JSON file or directory",
    )
    parser.add_argument(
        "--corpus",
        choices=["all", "declassified", "opinion"],
        default="all",
        help="Filter by corpus",
    )
    parser.add_argument(
        "--json-out",
        type=str,
        default="",
        help="Optional path to write full stats JSON",
    )
    parser.add_argument(
        "--top-noise",
        type=int,
        default=8,
        help="List top N docs by layout/cable noise rate",
    )
    args = parser.parse_args()
    target = Path(args.path)

    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = sorted(p for p in target.glob("*.json") if not p.name.startswith("_"))
    else:
        console.print(f"[red]路径不存在: {target}[/]")
        sys.exit(1)

    stats: list[DocStats] = []
    for file_path in files:
        try:
            row = analyze_doc(file_path)
        except Exception as exc:
            console.print(f"[red]跳过[/] {file_path.name}: {exc}")
            continue
        if args.corpus != "all" and row.corpus != args.corpus:
            continue
        stats.append(row)

    if not stats:
        console.print("[yellow]无匹配文档[/]")
        sys.exit(0)

    table = Table(title=f"Chunk 统计 ({args.corpus})")
    table.add_column("doc_id", overflow="fold")
    table.add_column("corpus")
    table.add_column("chunks", justify="right")
    table.add_column("均长", justify="right")
    table.add_column("均字母", justify="right")
    table.add_column("空文本", justify="right")
    table.add_column("重复", justify="right")
    table.add_column("页码覆盖", justify="right")
    table.add_column("电报头", justify="right")
    table.add_column("版式噪声", justify="right")
    table.add_column("类型")

    for row in sorted(stats, key=lambda s: (-s.noise_rate, -s.chunks)):
        table.add_row(
            row.doc_id[:42],
            row.corpus,
            str(row.chunks),
            f"{row.avg_len:.0f}",
            f"{row.avg_alpha:.0f}",
            pct(row.empty_rate),
            pct(row.dup_rate),
            pct(row.page_rate),
            str(row.cable_noise),
            str(row.layout_noise),
            row.doc_type,
        )

    console.print(table)

    total_chunks = sum(s.chunks for s in stats)
    weighted_empty = sum(s.empty_rate * s.chunks for s in stats) / total_chunks if total_chunks else 0
    weighted_dup = sum(s.dup_rate * s.chunks for s in stats) / total_chunks if total_chunks else 0
    total_layout = sum(s.layout_noise for s in stats)
    console.print(
        f"\n[bold]合计[/] {len(stats)} docs · {total_chunks} chunks · "
        f"空文本 {pct(weighted_empty)} · 重复 {pct(weighted_dup)} · "
        f"版式噪声 {total_layout} chunks ({pct(total_layout / total_chunks if total_chunks else 0)})"
    )

    noisy = sorted(stats, key=lambda s: s.noise_rate, reverse=True)[: args.top_noise]
    if noisy:
        console.print("\n[bold]版式/电报噪声最高（优先修 PDF 解析）[/]")
        for row in noisy:
            if row.layout_noise == 0 and row.cable_noise == 0:
                continue
            console.print(
                f"  • {row.doc_id}: 版式={row.layout_noise}/{row.chunks} "
                f"电报头={row.cable_noise}/{row.chunks} 页码={pct(row.page_rate)}"
            )

    if args.json_out:
        out = Path(args.json_out)
        payload = [
            {
                "doc_id": s.doc_id,
                "corpus": s.corpus,
                "chunks": s.chunks,
                "avg_len": round(s.avg_len, 1),
                "avg_alpha": round(s.avg_alpha, 1),
                "empty_rate": round(s.empty_rate, 4),
                "dup_rate": round(s.dup_rate, 4),
                "page_rate": round(s.page_rate, 4),
                "cable_noise_chunks": s.cable_noise,
                "layout_noise_chunks": s.layout_noise,
                "noise_rate": round(s.noise_rate, 4),
                "doc_type": s.doc_type,
            }
            for s in stats
        ]
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        console.print(f"\n[green]已写入[/] {out}")


if __name__ == "__main__":
    main()
