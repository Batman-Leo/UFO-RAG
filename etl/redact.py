from __future__ import annotations

import re

# Common redaction patterns in declassified PDFs
_REDACT_PATTERNS = [
    re.compile(r"[█■□▓▒░]{2,}"),  # solid black blocks
    re.compile(r"\[+\s*REDACTED\s*\]+", re.IGNORECASE),
    re.compile(r"\(+\s*REDACTED\s*\)+", re.IGNORECASE),
    re.compile(r"\bCLASSIFIED\b", re.IGNORECASE),
]

_PLACEHOLDER = "[REDACTED]"


def has_redactions(text: str) -> bool:
    return any(p.search(text) for p in _REDACT_PATTERNS)


def clean_redactions(text: str) -> tuple[str, bool]:
    """Replace redaction markers with [REDACTED] placeholder."""
    found = has_redactions(text)
    cleaned = text
    for pattern in _REDACT_PATTERNS:
        cleaned = pattern.sub(_PLACEHOLDER, cleaned)
    # Collapse consecutive placeholders
    cleaned = re.sub(r"(?:\[REDACTED\]\s*){2,}", _PLACEHOLDER, cleaned)
    return cleaned.strip(), found
