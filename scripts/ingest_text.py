#!/usr/bin/env python3
"""Ingest plain text (.txt/.md) into Qdrant.

Used for P0 opinion corpus (e.g., Bashar lecture transcripts).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from rich.console import Console

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.chunker import TextChunk, chunk_document  # noqa: E402
from etl.parser import PageBlock, ParsedDocument  # noqa: E402
from retrieval.vector_store import VectorStore  # noqa: E402

console = Console()


def corpus_from_path(path: Path) -> str:
    parts = {p.name for p in path.resolve().parents}
    if "opinion" in parts:
        return "opinion"
    return "declassified"


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("---", 3)
    if end == -1:
        return {}, text
    front = text[3:end].strip()
    body = text[end + 3 :].lstrip()
    meta: dict[str, str] = {}
    for line in front.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        meta[key.strip()] = val.strip()
    return meta, body


def text_to_doc(doc_id: str, source: str, text: str, *, corpus: str) -> ParsedDocument:
    meta, body = parse_frontmatter(text)
    doc_type = meta.get("doc_type", "memo")

    from etl.nlp_chunker import split_markdown_into_blocks

    sections = split_markdown_into_blocks(body)
    blocks: list[PageBlock] = []
    for heading, section in sections:
        block_text = f"## {heading}\n\n{section}".strip() if heading else section
        if block_text.strip():
            blocks.append(PageBlock(page=None, text=block_text.strip()))

    if not blocks:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        blocks = [PageBlock(page=None, text=p) for p in paragraphs[:2000]]
    if not blocks:
        blocks = [PageBlock(page=None, text=body.strip() or "")]

    return ParsedDocument(
        doc_id=doc_id,
        source=source,
        corpus=corpus,
        blocks=blocks,
        metadata=meta,
        doc_type=doc_type,
    )


def save_processed_chunks(chunks: list[TextChunk], doc_id: str) -> Path:
    import json

    out_dir = settings.data_processed_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{doc_id}.json"
    out_path.write_text(
        json.dumps([c.to_dict() for c in chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return out_path


def ingest_file(path: Path, corpus: str | None = None) -> int:
    path = Path(path)
    corpus = corpus or corpus_from_path(path)

    console.print(f"[bold]解析[/] {path.name} (corpus={corpus})")

    text = load_text(path)
    doc = text_to_doc(path.stem, path.name, text, corpus=corpus)
    chunks = chunk_document(doc)

    save_processed_chunks(chunks, path.stem)

    if chunks:
        store = VectorStore()
        store.ensure_collection()
        store.upsert_chunks(chunks)
        console.print(f"[green]入库[/] {len(chunks)} chunks → Qdrant")

    return len(chunks)


def ingest_directory(directory: Path, corpus: str | None = None, patterns: list[str] | None = None) -> dict[str, int]:
    directory = Path(directory)
    if not directory.exists():
        raise FileNotFoundError(f"目录不存在: {directory}")

    patterns = patterns or ["*.txt", "*.md"]
    files: list[Path] = []
    for pat in patterns:
        files.extend(sorted(directory.glob(pat)))
    # de-dupe; skip folder README
    files = sorted(
        f for f in {p.resolve() for p in files}
        if f.name.lower() != "readme.md"
    )

    results: dict[str, int] = {}
    if not files:
        console.print(f"[yellow]未找到文本文件: {directory}/{patterns}[/]")
        return results

    for f in files:
        try:
            n = ingest_file(f, corpus=corpus)
            results[f.name] = n
        except Exception as exc:
            console.print(f"[red]失败[/] {f.name}: {exc}")
            results[f.name] = -1
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="UFO RAG — 文本入库管道（P0）")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(settings.data_raw_dir / "opinion"),
        help="文本文件或目录路径（默认 data/raw/opinion）",
    )
    parser.add_argument(
        "--corpus",
        choices=["declassified", "opinion"],
        default=None,
        help="语料库类型；目录模式下可覆盖自动检测",
    )
    args = parser.parse_args()

    target = Path(args.path)
    if target.is_file():
        ingest_file(target, corpus=args.corpus)
        return
    if target.is_dir():
        res = ingest_directory(target, corpus=args.corpus)
        console.print(res)
        return

    console.print(f"[red]路径不存在: {target}[/]")
    sys.exit(1)


if __name__ == "__main__":
    main()
