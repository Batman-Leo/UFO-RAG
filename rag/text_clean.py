from __future__ import annotations

import re

_HTML_TAG_RE = re.compile(r"<[^>]+>", re.IGNORECASE)
_TABLE_ROW_RE = re.compile(r"</?(?:table|tr|td|th|thead|tbody|tfoot)[^>]*>", re.IGNORECASE)
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")


def strip_display_noise(text: str) -> str:
    """Remove HTML/table residue and collapse whitespace for display and LLM context."""
    if not text:
        return ""

    cleaned = _TABLE_ROW_RE.sub(" ", text)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)

    try:
        from bs4 import BeautifulSoup

        if "<" in cleaned and ">" in cleaned:
            cleaned = BeautifulSoup(cleaned, "html.parser").get_text(separator=" ")
    except Exception:
        pass

    lines: list[str] = []
    for line in cleaned.splitlines():
        line = _MULTI_SPACE_RE.sub(" ", line).strip()
        if not line:
            continue
        if re.fullmatch(r"[\W_]+", line):
            continue
        lines.append(line)

    result = "\n".join(lines)
    result = _MULTI_NL_RE.sub("\n\n", result)
    return result.strip()
