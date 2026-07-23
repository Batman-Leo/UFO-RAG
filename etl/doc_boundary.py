"""Detect logical document boundaries and merge pages within the same letter/report."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from etl.parser import PageBlock

# Cable: PAGE 01 starts a new cable; PAGE 02+ continues the current one.
_CABLE_PAGE_01 = re.compile(r"\bPAGE\s*0*1\b", re.IGNORECASE)
_CABLE_PAGE_CONT = re.compile(r"\bPAGE\s*0*(?:[2-9]|\d{2,})\b", re.IGNORECASE)
_CABLE_MRN = re.compile(r"\bMRN\s*:", re.IGNORECASE)

# USG memo / letterheads
_MEMORANDUM = re.compile(r"\bMEMORANDUM\b", re.IGNORECASE)
_MEMO_FIELD = re.compile(r"\b(?:TO|FROM|SUBJECT)\b\s*[:\-]", re.IGNORECASE)
_DEAR = re.compile(r"(?im)^\s*Dear\s+[A-Za-z]")
_OPTIONAL_FORM = re.compile(r"OPTIONAL\s+FORM\s+NO", re.IGNORECASE)


@dataclass
class DocumentUnit:
    """One logical letter/report/cable spanning one or more pages."""

    unit_id: str
    blocks: list[PageBlock] = field(default_factory=list)
    page_start: int | None = None
    page_end: int | None = None

    @property
    def text(self) -> str:
        return "\n\n".join(b.text for b in self.blocks if b.text.strip())


def _group_blocks_by_page(blocks: list[PageBlock]) -> list[tuple[int | None, list[PageBlock]]]:
    """Preserve first-seen page order while grouping blocks that share a page number."""
    buckets: dict[tuple[int, int], list[PageBlock]] = {}
    order_keys: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for idx, block in enumerate(blocks):
        # Numbered pages collapse; unpaged blocks stay separate so markdown
        # sections can still open new units when boundary signals fire.
        key = (block.page, 0) if block.page is not None else (10**9, idx)
        if key not in seen:
            seen.add(key)
            order_keys.append(key)
            buckets[key] = []
        buckets[key].append(block)
    return [(k[0] if k[0] < 10**9 else None, buckets[k]) for k in order_keys]


def is_document_start(text: str, *, is_first: bool = False) -> bool:
    """Return True if *text* looks like the start of a new letter/cable/report."""
    if is_first:
        return True
    head = (text or "")[:1200]
    if not head.strip():
        return False

    # Cable continuation pages must not open a new unit.
    if _CABLE_PAGE_CONT.search(head) and not _CABLE_PAGE_01.search(head):
        return False
    if _CABLE_PAGE_01.search(head) or _CABLE_MRN.search(head):
        return True

    if _MEMORANDUM.search(head) and _MEMO_FIELD.search(head):
        return True
    if _OPTIONAL_FORM.search(head) and _MEMORANDUM.search(head):
        return True
    if _DEAR.search(head):
        return True
    return False


def detect_and_merge_documents(blocks: list[PageBlock]) -> list[DocumentUnit]:
    """Merge PageBlocks into DocumentUnits using page-level boundary heuristics.

    Fallback: if no interior boundaries fire, the whole PDF becomes one unit.
    """
    if not blocks:
        return []

    page_groups = _group_blocks_by_page(blocks)
    units: list[DocumentUnit] = []
    current: DocumentUnit | None = None

    for group_idx, (page, page_blocks) in enumerate(page_groups):
        page_text = "\n".join(b.text for b in page_blocks)
        start = is_document_start(page_text, is_first=(group_idx == 0 or current is None))
        if start:
            current = DocumentUnit(
                unit_id=f"u{len(units):04d}",
                blocks=[],
                page_start=page,
                page_end=page,
            )
            units.append(current)
        assert current is not None
        current.blocks.extend(page_blocks)
        if page is not None:
            if current.page_start is None:
                current.page_start = page
            current.page_end = page
        elif current.page_start is None and current.page_end is None:
            current.page_start = None
            current.page_end = None

    return units or [
        DocumentUnit(unit_id="u0000", blocks=list(blocks), page_start=None, page_end=None)
    ]
