"""Table-aware segment splitting for chunking."""
from __future__ import annotations

import re
from typing import Iterable

from config.settings import settings
from etl.nlp_chunker import count_tokens
from etl.parser import PageBlock

# Markdown table row: | cell | cell |
_MD_TABLE_LINE = re.compile(r"^\s*\|.+\|\s*$")
_MD_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")


def is_markdown_table_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return False
    return bool(_MD_TABLE_LINE.match(stripped) or _MD_TABLE_SEP.match(stripped))


def split_text_and_tables(text: str) -> list[tuple[str, str]]:
    """Split plain text into ordered ('text'|'table', content) segments."""
    if not text or not text.strip():
        return []

    lines = text.splitlines()
    segments: list[tuple[str, str]] = []
    buf: list[str] = []
    in_table = False

    def flush(kind: str) -> None:
        nonlocal buf
        body = "\n".join(buf).strip()
        buf = []
        if body:
            segments.append((kind, body))

    for line in lines:
        table_line = is_markdown_table_line(line)
        if table_line and not in_table:
            flush("text")
            in_table = True
            buf = [line]
        elif table_line and in_table:
            buf.append(line)
        elif not table_line and in_table:
            # blank line inside a table — keep if still tabular neighborhood
            if not line.strip():
                buf.append(line)
            else:
                flush("table")
                in_table = False
                buf = [line]
        else:
            buf.append(line)

    flush("table" if in_table else "text")
    return segments


def atomic_table_pieces(table_text: str, *, max_tokens: int | None = None) -> list[str]:
    """Keep a table as one piece; if over budget, split by row groups with repeated header."""
    limit = max_tokens or settings.chunk_size_tokens
    text = table_text.strip()
    if not text:
        return []
    if count_tokens(text) <= limit:
        return [text]

    lines = text.splitlines()
    header: list[str] = []
    body_start = 0
    if len(lines) >= 2 and is_markdown_table_line(lines[0]):
        header = [lines[0]]
        body_start = 1
        if is_markdown_table_line(lines[1]) and _MD_TABLE_SEP.match(lines[1].strip()):
            header.append(lines[1])
            body_start = 2

    pieces: list[str] = []
    current = list(header)
    for line in lines[body_start:]:
        candidate = current + [line]
        if current is not header and count_tokens("\n".join(candidate)) > limit and len(current) > len(header):
            pieces.append("\n".join(current).strip())
            current = list(header) + [line]
        else:
            current = candidate
    if current:
        body = "\n".join(current).strip()
        if body:
            pieces.append(body)
    return pieces or [text]


def iter_unit_segments(blocks: Iterable[PageBlock]) -> list[tuple[str, str, int | None]]:
    """Yield (kind, text, page) from unit blocks; tables stay atomic, prose may embed md tables."""
    out: list[tuple[str, str, int | None]] = []
    prose_buf: list[tuple[str, int | None]] = []

    def flush_prose() -> None:
        nonlocal prose_buf
        if not prose_buf:
            return
        joined = "\n\n".join(t for t, _ in prose_buf if t.strip())
        page = next((p for _, p in prose_buf if p is not None), prose_buf[0][1])
        prose_buf = []
        if not joined.strip():
            return
        for kind, content in split_text_and_tables(joined):
            out.append((kind, content, page))

    for block in blocks:
        btype = (getattr(block, "block_type", None) or "text").lower()
        text = (block.text or "").strip()
        if not text:
            continue
        if btype == "table":
            flush_prose()
            out.append(("table", text, block.page))
        else:
            prose_buf.append((text, block.page))
    flush_prose()
    return out
