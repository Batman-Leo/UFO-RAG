from __future__ import annotations

import re

# 观点语料中的已知人物/实体；aliases 含常见错别字与英文名
OPINION_ENTITIES: tuple[dict[str, tuple[str, ...]], ...] = (
    {
        "canonical": "巴夏",
        "aliases": (
            "巴夏",
            "巴峡",
            "八夏",
            "吧夏",
            "bashar",
            "basshar",
            "darryl anka",
            "darrylanka",
            "达里尔·安卡",
            "达里尔安卡",
        ),
        "search_boost": ("Bashar", "Darryl Anka", "传讯者"),
    },
)


def _norm(text: str) -> str:
    return text.lower().strip()


def detect_opinion_entity(query: str) -> str | None:
    """若查询提及已知观点实体（含别名/错别字），返回 canonical 名称。"""
    lower = _norm(query)
    for entity in OPINION_ENTITIES:
        for alias in entity["aliases"]:
            a = _norm(alias)
            if a in lower or alias in query:
                return entity["canonical"]
    return None


def opinion_entity_aliases() -> tuple[str, ...]:
    aliases: list[str] = []
    for entity in OPINION_ENTITIES:
        aliases.extend(entity["aliases"])
    return tuple(aliases)


def normalize_opinion_query(query: str) -> str:
    """将别名替换为 canonical，并补充 embedding 友好的检索词。"""
    normalized = query
    boost_terms: list[str] = []

    for entity in OPINION_ENTITIES:
        canonical = entity["canonical"]
        matched = False
        for alias in entity["aliases"]:
            if alias == canonical:
                continue
            pattern = re.compile(re.escape(alias), re.IGNORECASE)
            if pattern.search(normalized):
                normalized = pattern.sub(canonical, normalized)
                matched = True
        if matched or canonical in normalized:
            for term in entity["search_boost"]:
                if term.lower() not in _norm(normalized):
                    boost_terms.append(term)

    if boost_terms:
        normalized = f"{normalized} {' '.join(boost_terms)}"
    return normalized.strip()
