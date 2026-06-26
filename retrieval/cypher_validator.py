from __future__ import annotations

import re

FORBIDDEN = re.compile(
    r"\b(CREATE|DELETE|SET|MERGE|REMOVE|DROP|LOAD|FOREACH|CALL\s+\{)\b",
    re.IGNORECASE,
)
ALLOWED = re.compile(
    r"^\s*(MATCH|RETURN|WITH|WHERE|ORDER\s+BY|LIMIT|SKIP|UNWIND|OPTIONAL\s+MATCH)",
    re.IGNORECASE | re.MULTILINE,
)


def validate_cypher(cypher: str) -> None:
    """Raise ValueError if query is not read-only."""
    stripped = cypher.strip()
    if not stripped:
        raise ValueError("Empty Cypher query")
    if FORBIDDEN.search(stripped):
        raise ValueError("Write operations are not allowed in graph queries")
    if not ALLOWED.search(stripped):
        raise ValueError("Query must start with MATCH/RETURN/WITH")
