from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console

from config.settings import settings
from etl.chunker import TextChunk, chunk_document, chunks_to_records
from etl.parser import MinerUParser, ParsedDocument
from retrieval.vector_store import VectorStore

console = Console()


def corpus_from_path(path: Path) -> str:
    parts = {p.name for p in path.resolve().parents}
    if "opinion" in parts:
        return "opinion"
    return "declassified"


def process_pdf(pdf_path: Path, corpus: str | None = None) -> list[TextChunk]:
    corpus = corpus or corpus_from_path(pdf_path)
    parser = MinerUParser()
    doc = parser.parse(pdf_path, corpus=corpus)
    return chunk_document(doc)


def process_from_mineru(doc_id: str, corpus: str = "declassified") -> list[TextChunk]:
    """Chunk + clean from existing MinerU output only (no MinerU CLI)."""
    parser = MinerUParser()
    doc = parser.parse_from_mineru(doc_id, corpus=corpus)
    return chunk_document(doc)


def ingest_from_mineru(
    doc_id: str,
    corpus: str = "declassified",
    *,
    upsert: bool = True,
    link_graph: bool = True,
) -> list[TextChunk]:
    """Full pipeline from cached MinerU output → processed JSON + Qdrant."""
    console.print(f"[bold]解析[/] {doc_id} (from MinerU cache, corpus={corpus})")
    chunks = process_from_mineru(doc_id, corpus)
    save_processed_chunks(chunks, doc_id)
    if upsert and chunks:
        store = VectorStore()
        store.ensure_collection()
        store.upsert_chunks(chunks)
        console.print(f"[green]入库[/] {len(chunks)} chunks → Qdrant")
    if link_graph and chunks and corpus == "declassified":
        try:
            from etl.ner import link_chunks_to_graph
            from retrieval.graph_store import GraphStore

            graph = GraphStore()
            n = link_chunks_to_graph(chunks, graph)
            if n:
                console.print(f"[green]图谱[/] {n} 条 MENTIONED_IN 关联")
        except Exception as exc:
            console.print(f"[yellow]图谱关联跳过[/] {exc}")
    return chunks


def save_processed_chunks(chunks: list[TextChunk], doc_id: str) -> Path:
    out_dir = settings.data_processed_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{doc_id}.json"
    out_path.write_text(
        json.dumps(chunks_to_records(chunks), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return out_path


def ingest_pdf(
    pdf_path: Path,
    corpus: str | None = None,
    *,
    upsert: bool = True,
    link_graph: bool = True,
) -> list[TextChunk]:
    """Full P0 pipeline for a single PDF."""
    pdf_path = Path(pdf_path)
    corpus = corpus or corpus_from_path(pdf_path)
    console.print(f"[bold]解析[/] {pdf_path.name} (corpus={corpus})")

    chunks = process_pdf(pdf_path, corpus)
    save_processed_chunks(chunks, pdf_path.stem)

    if upsert and chunks:
        store = VectorStore()
        store.ensure_collection()
        store.upsert_chunks(chunks)
        console.print(f"[green]入库[/] {len(chunks)} chunks → Qdrant")

    if link_graph and chunks and corpus == "declassified":
        try:
            from etl.ner import link_chunks_to_graph
            from retrieval.graph_store import GraphStore

            graph = GraphStore()
            n = link_chunks_to_graph(chunks, graph)
            if n:
                console.print(f"[green]图谱[/] {n} 条 MENTIONED_IN 关联")
        except Exception as exc:
            console.print(f"[yellow]图谱关联跳过[/] {exc}")

    return chunks


def ingest_directory(
    directory: Path,
    corpus: str | None = None,
    pattern: str = "*.pdf",
) -> dict[str, int]:
    directory = Path(directory)
    if not directory.exists():
        raise FileNotFoundError(f"目录不存在: {directory}")

    results: dict[str, int] = {}
    pdfs = sorted(directory.glob(pattern))
    if not pdfs:
        console.print(f"[yellow]未找到 PDF: {directory}/{pattern}[/]")
        return results

    for pdf in pdfs:
        try:
            chunks = ingest_pdf(pdf, corpus=corpus)
            results[pdf.name] = len(chunks)
        except Exception as exc:
            console.print(f"[red]失败[/] {pdf.name}: {exc}")
            results[pdf.name] = -1
    return results
