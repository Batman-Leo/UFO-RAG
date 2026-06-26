from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from config.settings import settings


@lru_cache(maxsize=1)
def load_full_corpus_text() -> str:
    """Concatenate all processed chunks for full-context baseline."""
    blocks: list[str] = []
    processed = settings.data_processed_dir
    for path in sorted(processed.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        for record in records:
            text = (record.get("text") or "").strip()
            if len(text) < 20:
                continue
            doc_id = record.get("doc_id", path.stem)
            corpus = record.get("corpus", "?")
            page = record.get("page")
            page_str = f" p.{page}" if page is not None else ""
            blocks.append(f"[{doc_id}/{corpus}{page_str}]\n{text}")
    return "\n\n---\n\n".join(blocks)


def full_context_hits() -> list[dict]:
    """Single synthetic hit wrapping entire corpus for generator compatibility."""
    return [
        {
            "text": load_full_corpus_text(),
            "source": "full_corpus",
            "doc_id": "full_corpus",
            "corpus": "declassified",
            "score": 1.0,
            "rerank_score": 1.0,
        }
    ]
