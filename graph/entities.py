"""Knowledge graph seed entities and alias registry for Text-to-Cypher.

Seeds are derived from ingested corpus only (data/processed + opinion markdown).
No demo/placeholder nodes (e.g. TIC TAC, Area 51) unless they appear in corpus.
"""

from __future__ import annotations

# label, canonical name, aliases (lowercase matching)
GRAPH_ENTITIES: tuple[dict[str, object], ...] = (
    # --- Declassified events (verified in data/processed) ---
    {
        "label": "Event",
        "name": "格鲁吉亚UFO电报",
        "aliases": (
            "格鲁吉亚ufo",
            "ufos over georgia",
            "georgia ufo",
            "格鲁吉亚 ufo",
        ),
        "props": {
            "date": "2001",
            "description": "059uap00011 国务院电报：俄方否认轰炸，以 UFO 讽喻误报",
            "source_doc": "059uap00011",
            "corpus": "declassified",
        },
    },
    {
        "label": "Event",
        "name": "墨西哥国会外星生命证言",
        "aliases": (
            "墨西哥国会",
            "mexican congress alien",
            "alien life testimony mexico",
            "墨西哥外星生命",
        ),
        "props": {
            "date": "2023",
            "description": "059uap00013 政治周报提及墨西哥国会外星生命听证",
            "source_doc": "059uap00013",
            "corpus": "declassified",
        },
    },
    {
        "label": "Event",
        "name": "太空外星种族政策备忘录",
        "aliases": (
            "space alien race question",
            "外星种族政策",
            "alien race question",
            "59_214434",
        ),
        "props": {
            "date": "1963",
            "description": "国务院国际科学事务办公室备忘录",
            "source_doc": "59_214434_sp_16_[7.18.1963]",
            "corpus": "declassified",
        },
    },
    {
        "label": "Event",
        "name": "巴布亚新几内亚飞越查询",
        "aliases": (
            "papua new guinea overflights",
            "png overflights",
            "巴布亚新几内亚飞越",
        ),
        "props": {
            "date": "1985",
            "description": "dos-uap-d1 使馆电报：高空高速飞行器目击查询",
            "source_doc": "dos-uap-d1-cable-1-papua-new-guinea-january-1985",
            "corpus": "declassified",
        },
    },
    {
        "label": "Event",
        "name": "Western US Orbs 事件",
        "aliases": (
            "western us orbs",
            "orbs launching orbs",
            "美国西部光球",
            "western u.s. orbs",
        ),
        "props": {
            "date": "2026",
            "description": "western_us_event_slides：联邦执法人员目击橙红光球",
            "source_doc": "western_us_event_slides_5.08.2026",
            "corpus": "declassified",
        },
    },
    # --- Opinion events (bashar.md / aliens.md in corpus) ---
    {
        "label": "Event",
        "name": "罗斯威尔事件",
        "aliases": ("罗斯威尔", "roswell", "roswell incident"),
        "props": {
            "date": "1947",
            "description": "空军官方网页说明：MOGUL 气球残骸；人体模型误认；Case Closed",
            "source_doc": "af-roswell-report-web",
            "corpus": "declassified",
        },
    },
    {
        "label": "Event",
        "name": "凤凰城之光",
        "aliases": ("phoenix lights", "凤凰城之光", "凤凰城光"),
        "props": {
            "date": "1997",
            "description": "巴夏传讯提及；解密 PDF 语料未直接记载",
            "corpus": "opinion",
        },
    },
    {
        "label": "Event",
        "name": "霍普金斯维尔事件",
        "aliases": (
            "霍普金斯维尔事件",
            "霍普金斯维尔",
            "hopkinsville",
            "kelly hopkinsville",
            "kelly-hopkinsville",
            "小绿人事件",
        ),
        "props": {
            "date": "1955",
            "description": "aliens.md Wikipedia 汇编",
            "corpus": "opinion",
        },
    },
    {
        "label": "Event",
        "name": "孟照国事件",
        "aliases": ("孟照国事件", "孟照国", "凤凰山ufo", "凤凰山 ufo", "meng zhaoguo"),
        "props": {
            "date": "1994",
            "description": "aliens.md Wikipedia 汇编",
            "corpus": "opinion",
        },
    },
    # --- Locations ---
    {
        "label": "Location",
        "name": "格鲁吉亚",
        "aliases": ("georgia", "格鲁吉亚共和国"),
        "props": {"country": "Georgia", "corpus": "declassified"},
    },
    {
        "label": "Location",
        "name": "墨西哥",
        "aliases": ("mexico", "墨西哥城"),
        "props": {"country": "Mexico", "corpus": "declassified"},
    },
    {
        "label": "Location",
        "name": "巴布亚新几内亚",
        "aliases": ("papua new guinea", "png", "莫尔兹比港"),
        "props": {"country": "Papua New Guinea", "corpus": "declassified"},
    },
    {
        "label": "Location",
        "name": "美国西部",
        "aliases": ("western u.s.", "western us", "美国西部"),
        "props": {"country": "USA", "corpus": "declassified"},
    },
    # --- Organizations ---
    {
        "label": "Organization",
        "name": "美国国务院",
        "aliases": (
            "国务院",
            "department of state",
            "us department of state",
            "state department",
            "secstate",
        ),
        "props": {"type": "government", "country": "USA", "corpus": "declassified"},
    },
    {
        "label": "Organization",
        "name": "NASA",
        "aliases": ("nasa", "美国宇航局"),
        "props": {"type": "agency", "country": "USA", "corpus": "declassified"},
    },
    {
        "label": "Organization",
        "name": "INDOPACOM",
        "aliases": ("indopacom", "印太司令部"),
        "props": {"type": "military", "country": "USA", "corpus": "declassified"},
    },
    # --- Opinion alien races ---
    {
        "label": "AlienRace",
        "name": "小灰人",
        "aliases": ("小灰人", "灰人", "greys", "grey aliens", "gray aliens", "zetas"),
        "props": {"known_traits": "大头、黑眼、身材瘦小", "corpus": "opinion"},
    },
    {
        "label": "AlienRace",
        "name": "爬虫族",
        "aliases": ("爬虫族", "reptilians", "reptoid", "蜥蜴人"),
        "props": {"known_traits": "人形爬虫外貌", "corpus": "opinion"},
    },
    {
        "label": "AlienRace",
        "name": "北欧型",
        "aliases": ("北欧型", "nordics", "nordic aliens", "北欧外星人"),
        "props": {"known_traits": "金发、蓝眼、人形", "corpus": "opinion"},
    },
    {
        "label": "AlienRace",
        "name": "天狼星人",
        "aliases": ("天狼星人", "sirians", "sirian", "天狼星"),
        "props": {"known_traits": "常与 Dogon 传说、灵性 UFO 圈关联", "corpus": "opinion"},
    },
    {
        "label": "AlienRace",
        "name": "艾莎莎尼人",
        "aliases": (
            "艾莎莎尼人",
            "艾莎莎尼",
            "essassani",
            "essassanians",
            "莎莎尼",
            "planet essassani",
        ),
        "props": {"known_traits": "巴夏叙事：人类×灰人混血", "corpus": "opinion"},
    },
    {
        "label": "AlienRace",
        "name": "雅耶奥",
        "aliases": ("雅耶奥", "雅耶尔", "yahyel"),
        "props": {"known_traits": "巴夏叙事：参与帮助中国的混血文明", "corpus": "opinion"},
    },
    {
        "label": "Concept",
        "name": "阿努纳奇",
        "aliases": ("阿努纳奇", "阿姆纳奇", "anunnaki", "annunaki"),
        "props": {"category": "mesopotamian_deity_and_ancient_astronaut_narrative", "corpus": "opinion"},
    },
    # --- Persons ---
    {
        "label": "Person",
        "name": "孟照国",
        "aliases": ("孟照国", "meng zhaoguo"),
        "props": {"role": "声称接触者", "affiliation": "opinion"},
    },
    {
        "label": "Person",
        "name": "巴夏",
        "aliases": ("巴夏", "巴峡", "bashar", "darryl anka"),
        "props": {"role": "传讯者/观点来源", "affiliation": "opinion"},
    },
)

SEED_DOCUMENTS: tuple[dict[str, str], ...] = (
    {
        "doc_id": "059uap00011",
        "title": "UFOS Over Georgia (State Dept cable)",
        "source": "059uap00011.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "059uap00013",
        "title": "Mexico Weekly Political Blotter (alien testimony)",
        "source": "059uap00013.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "59_214434_sp_16_[7.18.1963]",
        "title": "Thoughts on the Space Alien Race Question",
        "source": "59_214434_sp_16_[7.18.1963].pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "dos-uap-d1-cable-1-papua-new-guinea-january-1985",
        "title": "PNG Inquiry re Overflights",
        "source": "dos-uap-d1-cable-1-papua-new-guinea-january-1985.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "western_us_event_slides_5.08.2026",
        "title": "Western US Orbs Launching Orbs",
        "source": "western_us_event_slides_5.08.2026.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "nasa-uap-d4-apollo-11-technical-crew-debriefing-1969",
        "title": "Apollo 11 Technical Crew Debriefing (1969)",
        "source": "nasa-uap-d4-apollo-11-technical-crew-debriefing-1969.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "dow-uap-d50-email-correspondence-indopacom-april-2025",
        "title": "INDOPACOM Email Correspondence (Apr 2025)",
        "source": "dow-uap-d50-email-correspondence-indopacom-april-2025.pdf",
        "classification_level": "declassified",
    },
    {
        "doc_id": "bashar",
        "title": "Bashar Opinion Corpus",
        "source": "bashar.md",
        "classification_level": "opinion",
    },
    {
        "doc_id": "af-roswell-report-web",
        "title": "The Roswell Report — Case Closed (Web Summary)",
        "source": "af-roswell-report-web.md",
        "classification_level": "declassified",
    },
    {
        "doc_id": "aliens",
        "title": "Alien Races Opinion Corpus",
        "source": "aliens.md",
        "classification_level": "opinion",
    },
)

SEED_RELATIONSHIPS: tuple[tuple[str, str, str, dict], ...] = (
    # Declassified document ↔ entity (evidence from processed corpus)
    ("格鲁吉亚UFO电报", "OCCURRED_AT", "格鲁吉亚", {}),
    ("格鲁吉亚UFO电报", "INVOLVES", "美国国务院", {}),
    ("059uap00011", "MENTIONED_IN", "格鲁吉亚UFO电报", {"corpus": "declassified"}),
    ("059uap00013", "MENTIONED_IN", "墨西哥国会外星生命证言", {"corpus": "declassified"}),
    ("墨西哥国会外星生命证言", "OCCURRED_AT", "墨西哥", {}),
    (
        "59_214434_sp_16_[7.18.1963]",
        "MENTIONED_IN",
        "太空外星种族政策备忘录",
        {"corpus": "declassified"},
    ),
    ("太空外星种族政策备忘录", "INVOLVES", "美国国务院", {}),
    (
        "dos-uap-d1-cable-1-papua-new-guinea-january-1985",
        "MENTIONED_IN",
        "巴布亚新几内亚飞越查询",
        {"corpus": "declassified"},
    ),
    ("巴布亚新几内亚飞越查询", "OCCURRED_AT", "巴布亚新几内亚", {}),
    (
        "western_us_event_slides_5.08.2026",
        "MENTIONED_IN",
        "Western US Orbs 事件",
        {"corpus": "declassified"},
    ),
    ("Western US Orbs 事件", "OCCURRED_AT", "美国西部", {}),
    (
        "af-roswell-report-web",
        "MENTIONED_IN",
        "罗斯威尔事件",
        {"corpus": "declassified"},
    ),
    # NASA Apollo corpus (document nodes linked at ingest; org node for queries)
    ("nasa-uap-d4-apollo-11-technical-crew-debriefing-1969", "MENTIONED_IN", "NASA", {"corpus": "declassified"}),
    ("dow-uap-d50-email-correspondence-indopacom-april-2025", "MENTIONED_IN", "INDOPACOM", {"corpus": "declassified"}),
    # Opinion layer
    ("巴夏", "DESCRIBES", "小灰人", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "天狼星人", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "艾莎莎尼人", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "雅耶奥", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "阿努纳奇", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "罗斯威尔事件", {"source_type": "opinion"}),
    ("巴夏", "DESCRIBES", "凤凰城之光", {"source_type": "opinion"}),
    ("艾莎莎尼人", "RELATED_TO", "小灰人", {"strength": "strong", "note": "bashar hybrid narrative"}),
    ("雅耶奥", "RELATED_TO", "艾莎莎尼人", {"strength": "medium", "note": "bashar china narrative"}),
    ("阿努纳奇", "RELATED_TO", "小灰人", {"strength": "weak", "note": "bashar degeneration narrative"}),
    ("霍普金斯维尔事件", "RELATED_TO", "小灰人", {"strength": "weak", "note": "alleged beings list"}),
    ("孟照国", "INVOLVES", "孟照国事件", {"role": "claimant"}),
    ("aliens", "MENTIONED_IN", "小灰人", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "爬虫族", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "北欧型", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "天狼星人", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "艾莎莎尼人", {"source": "zhihu/bashar"}),
    ("aliens", "MENTIONED_IN", "雅耶奥", {"source": "zhihu/bashar"}),
    ("aliens", "MENTIONED_IN", "阿努纳奇", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "霍普金斯维尔事件", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "孟照国事件", {"source": "wikipedia"}),
    ("aliens", "MENTIONED_IN", "巴夏", {"source": "zhihu/bashar"}),
    # bashar.md also documents these opinion entities (was missing → graph only hit aliens)
    ("bashar", "MENTIONED_IN", "巴夏", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "艾莎莎尼人", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "小灰人", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "雅耶奥", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "天狼星人", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "阿努纳奇", {"source": "bashar.md"}),
    ("bashar", "MENTIONED_IN", "罗斯威尔事件", {"source": "bashar.md"}),
    ("小灰人", "RELATED_TO", "罗斯威尔事件", {"strength": "cultural", "note": "opinion/bashar narrative"}),
    ("北欧型", "RELATED_TO", "小灰人", {"strength": "weak", "note": "ufology taxonomy"}),
    ("爬虫族", "RELATED_TO", "小灰人", {"strength": "weak", "note": "alleged beings list"}),
)

# Document relationships use doc_id as from node — handled separately in seed script


def resolve_entities_in_query(query: str) -> list[dict[str, str]]:
    """Return matched graph entities from natural language query."""
    lower = query.lower()
    matched: list[dict[str, str]] = []
    seen: set[str] = set()
    for ent in GRAPH_ENTITIES:
        name = str(ent["name"])
        if name in seen:
            continue
        for alias in (name, *ent["aliases"]):  # type: ignore[arg-type]
            a = str(alias).lower()
            if a in lower or alias in query:
                matched.append({"label": str(ent["label"]), "name": name})
                seen.add(name)
                break
    return matched
