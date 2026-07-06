from __future__ import annotations

import html
import re
from typing import Any

_CITATION_RE = re.compile(r"\[(\d+)\]")


_AGENCY_SHORT: dict[str, str] = {
    "Federal Bureau of Investigation": "FBI",
    "Federal Bureau of Investigation (FBI Laboratory / forensic artist)": "FBI",
    "Department of War / NASA": "DoW/NASA",
    "Department of War (FBI Laboratory graphic overlay)": "DoW/FBI",
    "National Aeronautics and Space Administration": "NASA",
}


def citation_tooltip(cite: dict[str, Any]) -> str:
    doc_id = cite.get("doc_id") or cite.get("source") or "unknown"
    page = cite.get("page")
    parts = [f"来源：{doc_id}"]
    if page is not None:
        parts.append(f"p.{page}")
    agency_raw = cite.get("agency") or ""
    if agency_raw:
        agency_label = _AGENCY_SHORT.get(agency_raw, agency_raw)
        parts.append(agency_label)
    elif cite.get("source_url"):
        parts.append("war.gov")
    return " · ".join(parts)


def inject_citation_superscripts(content: str, citations: list[dict[str, Any]]) -> str:
    """Replace [1] markers with HTML superscripts that show source on hover."""
    if not content or not citations:
        return content

    index_map = {int(c["index"]): c for c in citations if c.get("index") is not None}

    def _replace(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        cite = index_map.get(idx)
        if not cite:
            return match.group(0)
        tip = html.escape(citation_tooltip(cite), quote=True)
        return f'<sup class="ufo-cite" title="{tip}">{idx}</sup>'

    return _CITATION_RE.sub(_replace, content)
