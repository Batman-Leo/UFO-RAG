from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from config.settings import settings

WAR_GOV_RELEASE_BASE = "https://www.war.gov/medialink/ufo/release_1"


@lru_cache(maxsize=1)
def _load_overrides() -> dict[str, Any]:
    path = settings.project_root / "data" / "source_links.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def official_pdf_url(doc_id: str | None) -> str | None:
    """Build war.gov PDF URL from processed doc_id (stem)."""
    if not doc_id:
        return None
    stem = doc_id.removesuffix(".pdf").strip()
    if not stem:
        return None
    overrides = _load_overrides().get("documents") or {}
    if stem in overrides:
        return overrides[stem]
    return f"{WAR_GOV_RELEASE_BASE}/{stem}.pdf"


def resolve_hit_source_url(hit: dict[str, Any]) -> str | None:
    """Resolve an official link for a retrieval hit or citation."""
    if hit.get("source_url"):
        return hit["source_url"]

    image_overrides = _load_overrides().get("images") or {}
    asset_url = hit.get("asset_url")
    if asset_url:
        filename = Path(asset_url).name
        for key in (filename, Path(asset_url).stem):
            entry = image_overrides.get(key)
            if isinstance(entry, str):
                return entry
            if isinstance(entry, dict) and entry.get("url"):
                return entry["url"]

    source_pdf = hit.get("source_pdf")
    if source_pdf:
        return official_pdf_url(str(source_pdf))

    corpus = hit.get("corpus")
    if corpus == "declassified":
        doc_id = hit.get("doc_id") or hit.get("source_doc")
        if doc_id:
            return official_pdf_url(str(doc_id))
    return None
