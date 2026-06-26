from __future__ import annotations

import re
from typing import Any

# State Department cable / telegram boilerplate
_PAGE_HEADER = re.compile(
    r"^PAGE\s*0?\d{1,2}\s+[A-Z0-9 ]+\s+\d{1,2}\s+OF\s+\d{1,2}",
    re.IGNORECASE | re.MULTILINE,
)
_PAGE_HEADER_GLUED = re.compile(
    r"PAGE\s*0?\d{1,2}\s+[A-Z]{3,}\d{4,}.*ACTION",
    re.IGNORECASE,
)
_ACTION_LINE = re.compile(r"^ACTION\s*[\w-]+", re.IGNORECASE)
_ACTION_GLUED = re.compile(r"ACTION[A-Z]{2,}-\d{2}", re.IGNORECASE)
_INFO_DIST_LINE = re.compile(r"^INFO\s+[\w-]+(?:\s+[\w-]+)+", re.IGNORECASE)
_INFO_GLUED = re.compile(r"^INFO[A-Z0-9-]+(?:/[0-9]{3}W)?\s*$", re.IGNORECASE)
_ROUTING_CODE = re.compile(
    r"^(?:--)?[0-9A-Z]{3,4}\s*\d{6,}/\d+\s*$|^[0-9A-Z]{3,4}\d{6,}/\d+\s*$",
    re.IGNORECASE,
)
_PRIORITY_LINE = re.compile(
    r"^P\s*\d{6,}[A-Z]?\s+[A-Z]{3}\s+\d{2}\s*$|^P\d{6,}[A-Z]{3}\d{2}$",
    re.IGNORECASE,
)
_FM_TO_LINE = re.compile(r"^(?:FM|TO|INFO)\s+[A-Z0-9 ]{8,}$", re.IGNORECASE)
_FM_TO_GLUED = re.compile(r"^(?:FM|TO|INFO)[A-Z0-9]{10,}$", re.IGNORECASE)
_DTG_LINE = re.compile(r"^O?\d{6,}Z[A-Z]{3}\d{2}\s*$", re.IGNORECASE)
_SECTION_MARKER = re.compile(
    r"^(?:CONFIDENTIAL|CONFIDENTIAE|CO\s*NFIDENTIAL|CO[t\\~]?\s*FIDEMTIAL|"
    r"IUNCLASSI\s*F[lI]?\s*ED|COMFIDEMTIAL)\s*(?:SECTION\s+\d+\s+OF\s+\d+)?",
    re.IGNORECASE,
)
_DECLASS_STAMP = re.compile(
    r"declassified in full|release in full|released\s*in\s*full|"
    r"john\s*powers|acting[- ]?director|"
    r"(?:us\s*)?department\s*of\s*state|jusdepartmentofstate",
    re.IGNORECASE,
)
_CLASSIFICATION_BANNER = re.compile(
    r"^#+\s*(?:UNCLASSIFIED|CONFIDENTIAL|SECRET(?:/NOFORN)?)\s*$",
    re.IGNORECASE,
)
_CLASSIFICATION_ONLY = re.compile(
    r"^(?:UNCLASSIFIED|CONFIDENTIAL|SECRET|SBU|LIMITED\s*OFFICIAL\s*USE|"
    r"SENSITIVE(?:\s+FOR\s+)?|LIMITEDOFFICIALUSE[A-Z0-9]*)$",
    re.IGNORECASE,
)
_PAGE_OF = re.compile(r"^pagel?\s*of\s*\d+\s*$|^page\d+of\d+\s*$", re.IGNORECASE)
_POLITICAL_COLLECTIVE = re.compile(r"^[A-Z]+ POLITICAL COLLECTIVE$", re.IGNORECASE)
_CAPTIONS = re.compile(r"^Captions:\s*", re.IGNORECASE)
_DATE_ONLY = re.compile(r"^2/\d{1,2}/\d{4}\s*$")
_IMAGE_MD = re.compile(r"!\[[^\]]*\]\([^)]+\)")
_HTML_TAG = re.compile(r"<[^>]+>")
_METADATA_LINE = re.compile(
    r"^(?:MRN|Date/DTG|From|Subject|SUBJECT|TAGS|Reference|Action|Captions|E\.O\.?|E\.0\.)(?::|\s)",
    re.IGNORECASE,
)
_EMBASSY_ROUTE = re.compile(
    r"^(?:AMEMBASSY|USMISSION|SECDEF|JOINT STAFF)\s+[A-Z0-9 ]+$",
    re.IGNORECASE,
)
_METADATA_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"MRN:\s*(.+)", re.IGNORECASE), "mrn"),
    (re.compile(r"Date/DTG:\s*(.+)", re.IGNORECASE), "date"),
    (re.compile(r"From:\s*(.+)", re.IGNORECASE), "from"),
    (re.compile(r"Subject:\s*(.+)", re.IGNORECASE), "subject"),
    (re.compile(r"SUBJECT:\s*(.+)", re.IGNORECASE), "subject"),
    (re.compile(r"TAGS:\s*(.+)", re.IGNORECASE), "tags"),
    (re.compile(r"Reference:\s*(.+)", re.IGNORECASE), "reference"),
    (re.compile(r"E\.O\.?\s*:?\s*(?:12958:)?\s*(.+)", re.IGNORECASE), "eo"),
)


def detect_doc_type(text: str) -> str:
    sample = text[:6000].upper()
    cable_markers = (
        "FM AMEMBASSY",
        "FMAMEMBASSY",
        "SECSTATE",
        "SECSTATEWASHDC",
        "ACTION 10-00",
        "ACTIONPM-",
        "PAGE 01",
        "PAGE01",
        "MRN:",
        "AMEMBASSY",
        "LIMITEDOFFICIALUSE",
        "LIMITED OFFICIAL USE",
        "USCINCPAC",
    )
    if any(marker in sample for marker in cable_markers):
        return "cable"
    return "memo"


def extract_cable_metadata(text: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    for pattern, key in _METADATA_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        value = " ".join(match.group(1).split())
        if value and key not in meta:
            meta[key] = value
    page_match = re.search(
        r"PAGE\s*0?\d{1,2}\s+([A-Z]+)\s+(\d+)\s+\d{1,2}\s+OF\s+\d{1,2}",
        text,
        re.IGNORECASE,
    )
    if page_match:
        meta.setdefault("cable_origin", page_match.group(1))
        meta.setdefault("cable_number", page_match.group(2))
    return meta


def _is_layout_or_stamp_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if _CLASSIFICATION_BANNER.match(stripped):
        return True
    if _CLASSIFICATION_ONLY.match(stripped):
        return True
    if _PAGE_OF.match(stripped):
        return True
    if _DECLASS_STAMP.search(stripped):
        return True
    if _DATE_ONLY.match(stripped):
        return True
    if _CAPTIONS.match(stripped):
        return True
    if _POLITICAL_COLLECTIVE.match(stripped):
        return True
    if _IMAGE_MD.search(stripped) and alpha_char_count(stripped) < 80:
        return True
    if re.fullmatch(r"[A-Z\\~<>\/]{3,30}", stripped) and (
        "FID" in stripped.upper() or "CLASS" in stripped.upper()
    ):
        return True
    return False


def _is_boilerplate_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if _METADATA_LINE.match(stripped):
        return True
    if _PAGE_HEADER.match(stripped):
        return True
    if re.match(r"^PAGE\s*0?\d{1,2}\s+[A-Z0-9]{6,}\s*$", stripped, re.IGNORECASE):
        return True
    if re.match(r"^PAGE\s*0?\d{1,2}[A-Z0-9]{6,}\s*$", stripped, re.IGNORECASE):
        return True
    if _PAGE_HEADER_GLUED.search(stripped) and "SUMMARY" not in stripped.upper():
        return True
    if _ACTION_LINE.match(stripped):
        return True
    if _ACTION_GLUED.search(stripped):
        return True
    if _INFO_DIST_LINE.match(stripped):
        return True
    if _INFO_GLUED.match(stripped):
        return True
    if re.match(r"^INFO[A-Z0-9-/]{20,}$", stripped, re.IGNORECASE):
        return True
    if len(re.findall(r"[A-Z]{2,}-\d{2}", stripped)) >= 6 and "W" in stripped:
        return True
    if _ROUTING_CODE.match(stripped):
        return True
    if _PRIORITY_LINE.match(stripped):
        return True
    if _DTG_LINE.match(stripped):
        return True
    if _FM_TO_LINE.match(stripped):
        return True
    if _FM_TO_GLUED.match(stripped):
        return True
    if _EMBASSY_ROUTE.match(stripped):
        return True
    if re.match(r"^AMEMBASSY[A-Z]{3,}$", stripped, re.IGNORECASE):
        return True
    if _SECTION_MARKER.match(stripped) and len(stripped) < 80:
        return True
    if re.fullmatch(r"/\d{3}W", stripped):
        return True
    if re.match(r"^E\.O\.?\s*\d", stripped, re.IGNORECASE):
        return True
    if re.match(r"^SECSTATE[A-Z0-9]+$", stripped, re.IGNORECASE):
        return True
    if re.match(r"^USCINCPAC[A-Z0-9/\s]+$", stripped, re.IGNORECASE):
        return True
    if re.search(r"CSP-\d{4}-\d+", stripped):
        return True
    return False


def _strip_lines(text: str, *, cable: bool) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        line = _HTML_TAG.sub("", raw).strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if _is_layout_or_stamp_line(line):
            continue
        if cable and _is_boilerplate_line(line):
            continue
        if _IMAGE_MD.search(line):
            line = _IMAGE_MD.sub("", line).strip()
            if not line:
                continue
        lines.append(line)
    cleaned = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def clean_cable_text(text: str) -> str:
    return _strip_lines(text, cable=True)


def clean_memo_text(text: str) -> str:
    return _strip_lines(text, cable=False)


def clean_block_text(text: str, doc_type: str) -> str:
    if doc_type == "cable":
        return clean_cable_text(text)
    return clean_memo_text(text)


def prepare_document_text(
    blocks: list[str],
) -> tuple[str, dict[str, str], str]:
    """Detect type, extract metadata, return joined sample for metadata pass."""
    joined = "\n\n".join(blocks)
    doc_type = detect_doc_type(joined)
    metadata = extract_cable_metadata(joined) if doc_type == "cable" else {}
    if doc_type == "cable":
        metadata["doc_type"] = "cable"
    return joined, metadata, doc_type


def is_mostly_boilerplate(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return True
    boilerplate = sum(
        1 for ln in lines if _is_boilerplate_line(ln) or _is_layout_or_stamp_line(ln)
    )
    return boilerplate / len(lines) >= 0.6


_LAYOUT_MARKERS = re.compile(
    r"(?:"
    r"declassified in full|release in full|released\s*in\s*full|"
    r"unclassified|confidential|secret/noforn|limited\s*official\s*use|"
    r"pagel?\s*of\s*\d+|page\s*\d+\s*of\s*\d+|page\d+of\d+|"
    r"!\[[^\]]*\]\([^)]+\)|"
    r"indexing\s+data|notice:\s*this\s+document"
    r")",
    re.IGNORECASE,
)


def alpha_char_count(text: str) -> int:
    return len(re.sub(r"[^A-Za-z]", "", text))


def normalized_chunk_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def is_empty_chunk(text: str, *, min_alpha: int = 40) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return alpha_char_count(stripped) < min_alpha


def is_layout_noise_chunk(text: str) -> bool:
    """Cover sheet, classification stamps, image placeholders, cable headers."""
    if is_empty_chunk(text, min_alpha=1) and not text.strip():
        return True
    if is_mostly_boilerplate(text):
        return True
    stripped = text.strip()
    if not stripped:
        return True
    if _IMAGE_MD.fullmatch(stripped) or _IMAGE_MD.search(stripped) and alpha_char_count(stripped) < 80:
        return True
    markers = len(_LAYOUT_MARKERS.findall(stripped))
    alpha = alpha_char_count(stripped)
    if markers >= 2 and alpha < 120:
        return True
    if markers >= 1 and alpha < 40:
        return True
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    if lines and all(_LAYOUT_MARKERS.search(ln) or len(ln) < 25 for ln in lines) and alpha < 100:
        return True
    return False


def chunk_quality_issues(record: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    text = str(record.get("text", ""))
    if record.get("page") is None:
        issues.append("missing_page")
    alpha = re.sub(r"[^A-Za-z]", "", text)
    if len(alpha) < 40:
        issues.append("too_short")
    if is_mostly_boilerplate(text):
        issues.append("cable_noise")
    if is_layout_noise_chunk(text):
        issues.append("layout_noise")
    meta = record.get("metadata") or {}
    if meta.get("doc_type") == "cable" and not meta.get("subject") and record.get("chunk_index", 0) == 0:
        issues.append("missing_subject_metadata")
    return issues
