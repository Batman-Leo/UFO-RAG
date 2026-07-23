"""Temporal constraints for before/after questions (e.g. before Roswell → year < 1947)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from graph.entities import GRAPH_ENTITIES

Relation = Literal["before", "after"]

_BEFORE_PATTERNS = (
    r"\bbefore\b",
    r"\bprior to\b",
    r"\bearlier than\b",
    r"之前",
    r"以前",
    r"早于",
    r"先于",
)
_AFTER_PATTERNS = (
    r"\bafter\b",
    r"\blater than\b",
    r"之后",
    r"以后",
    r"晚于",
    r"随后",
)

_YEAR_IN_TEXT = re.compile(r"\b((?:18|19|20)\d{2})\b")


@dataclass(frozen=True)
class TemporalConstraint:
    relation: Relation
    anchor_name: str
    anchor_year: int

    def matches_year(self, year: int) -> bool:
        if self.relation == "before":
            return year < self.anchor_year
        return year > self.anchor_year

    def prompt_hint(self) -> str:
        if self.relation == "before":
            return (
                f"时间约束：问题要求找出发生在「{self.anchor_name}」"
                f"（{self.anchor_year}年）**之前**的事件。"
                f"只能列举年份严格小于 {self.anchor_year} 的事件；"
                f"禁止把 {self.anchor_year} 年及之后（如 {self.anchor_year + 1}、"
                f"{self.anchor_year + 2}）的事件说成发生在该事件之前。"
            )
        return (
            f"时间约束：问题要求找出发生在「{self.anchor_name}」"
            f"（{self.anchor_year}年）**之后**的事件。"
            f"只能列举年份严格大于 {self.anchor_year} 的事件。"
        )


def _year_from_props(props: dict[str, Any] | None) -> int | None:
    if not props:
        return None
    if props.get("year") is not None:
        try:
            return int(props["year"])
        except (TypeError, ValueError):
            pass
    date = str(props.get("date") or "")
    match = _YEAR_IN_TEXT.search(date)
    if match:
        return int(match.group(1))
    return None


def resolve_anchor_year(query: str) -> tuple[str, int] | None:
    """Resolve (canonical_name, year) from known graph entities mentioned in query."""
    lower = query.lower()
    best: tuple[str, int] | None = None
    best_alias_len = 0
    for ent in GRAPH_ENTITIES:
        name = str(ent["name"])
        year = _year_from_props(ent.get("props") if isinstance(ent.get("props"), dict) else None)  # type: ignore[arg-type]
        if year is None:
            continue
        for alias in (name, *ent.get("aliases", ())):  # type: ignore[misc]
            a = str(alias)
            if len(a) < 3:
                continue
            if a.lower() in lower or a in query:
                if len(a) > best_alias_len:
                    best = (name, year)
                    best_alias_len = len(a)
    return best


def parse_temporal_constraint(query: str) -> TemporalConstraint | None:
    """Detect before/after relative to a dated anchor entity (e.g. Roswell/1947)."""
    if not query or not query.strip():
        return None
    text = query.strip()
    lower = text.lower()

    def _find_pos(patterns: tuple[str, ...]) -> int | None:
        positions: list[int] = []
        for p in patterns:
            m = re.search(p, lower if "\\b" in p else text, flags=re.IGNORECASE)
            if m:
                positions.append(m.start())
        return min(positions) if positions else None

    before_pos = _find_pos(_BEFORE_PATTERNS)
    after_pos = _find_pos(_AFTER_PATTERNS)
    if before_pos is None and after_pos is None:
        return None
    if before_pos is not None and after_pos is not None:
        relation: Relation = "before" if before_pos <= after_pos else "after"
    elif before_pos is not None:
        relation = "before"
    else:
        relation = "after"

    anchor = resolve_anchor_year(text)
    if not anchor:
        return None
    name, year = anchor
    return TemporalConstraint(relation=relation, anchor_name=name, anchor_year=year)


def years_in_text(text: str) -> list[int]:
    return [int(y) for y in _YEAR_IN_TEXT.findall(text or "")]


def hit_satisfies_temporal(hit: dict[str, Any], constraint: TemporalConstraint) -> bool | None:
    """True/False if hit has usable years; None if no year signal (keep as soft evidence)."""
    meta = hit.get("metadata") if isinstance(hit.get("metadata"), dict) else {}
    text = hit.get("text") or hit.get("content") or ""
    years: list[int] = []
    for key in ("event_year", "year"):
        raw = hit.get(key)
        if raw is None and meta:
            raw = meta.get(key)
        if raw is not None:
            try:
                years.append(int(raw))
            except (TypeError, ValueError):
                pass
    years.extend(years_in_text(str(text)))
    # Also scan graph-style "year=1946" snippets
    years = sorted(set(years))
    if not years:
        return None
    # For "before": keep if ANY year strictly before anchor (chunk may discuss history)
    # Reject if ALL years are at/after anchor and none before.
    matching = [y for y in years if constraint.matches_year(y)]
    if matching:
        return True
    return False


def filter_hits_for_temporal(
    hits: list[dict[str, Any]],
    constraint: TemporalConstraint | None,
    *,
    prefer_matching: bool = True,
) -> list[dict[str, Any]]:
    """Prefer temporally matching hits; drop clearly violating ones when matches exist."""
    if not constraint or not hits:
        return hits
    matching: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    violating: list[dict[str, Any]] = []
    for hit in hits:
        verdict = hit_satisfies_temporal(hit, constraint)
        if verdict is True:
            matching.append(hit)
        elif verdict is False:
            violating.append(hit)
        else:
            unknown.append(hit)
    if prefer_matching and matching:
        # Keep matching first, then unknown (no year), drop clear violators.
        return matching + unknown
    if matching or unknown:
        return matching + unknown
    # Nothing matched — keep original so the model can say insufficient evidence.
    return hits


def build_temporal_event_cypher(constraint: TemporalConstraint, *, limit: int = 20) -> str:
    op = "<" if constraint.relation == "before" else ">"
    return f"""
MATCH (e:Event)
WHERE e.year IS NOT NULL AND e.year {op} {int(constraint.anchor_year)}
OPTIONAL MATCH (e)-[:MENTIONED_IN]->(d:Document)
RETURN e.name AS entity, e.year AS event_year, e.date AS event_date,
       e.corpus AS entity_corpus,
       d.doc_id AS doc_id, d.title AS title, d.source AS source,
       coalesce(d.corpus, d.classification_level) AS corpus
ORDER BY e.year {"DESC" if constraint.relation == "after" else "ASC"}
LIMIT {int(limit)}
""".strip()
