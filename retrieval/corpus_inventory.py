from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from agents.entities import OPINION_ENTITIES
from config.settings import settings
from graph.entities import GRAPH_ENTITIES

_SKIP_PROCESSED = frozenset(
    {
        "bashar.json",
        "aliens.json",
        "_chunk_stats_declassified.json",
        ".graph_extract_state.json",  # state file written by extract_graph_entities.py
    }
)


@lru_cache(maxsize=1)
def _load_alien_race_sections() -> list[str]:
    path = settings.data_processed_dir / "aliens.json"
    if not path.exists():
        return []
    records = json.loads(path.read_text(encoding="utf-8"))
    races: list[str] = []
    for record in records:
        text = record.get("text") or ""
        if text.startswith("## ") and "来源" not in text and "联动" not in text:
            if "类型总览" in text or "关系图" in text or "演示问题" in text or "变更日志" in text:
                continue
            title = text.removeprefix("## ").strip()
            if title:
                races.append(title)
    return races


def _list_declassified_docs() -> list[dict[str, str]]:
    docs: list[dict[str, str]] = []
    for path in sorted(settings.data_processed_dir.glob("*.json")):
        if path.name in _SKIP_PROCESSED:
            continue
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not records or not isinstance(records, list):
            continue
        first = records[0]
        if first.get("corpus") not in (None, "declassified"):
            continue
        meta = first.get("metadata") or {}
        title = (
            meta.get("subject")
            or meta.get("title")
            or first.get("doc_id")
            or path.stem
        )
        docs.append(
            {
                "doc_id": str(first.get("doc_id") or path.stem),
                "title": str(title),
                "source": str(first.get("source") or path.name),
            }
        )
    return docs


def _list_graph_alien_races() -> list[str]:
    return [
        str(item["name"])
        for item in GRAPH_ENTITIES
        if item.get("label") == "AlienRace"
    ]


def _list_opinion_entities() -> list[str]:
    return [str(item["canonical"]) for item in OPINION_ENTITIES]


def _list_multimodal_images() -> list[dict[str, str]]:
    manifest_path = settings.data_raw_dir / "declassified" / "images" / "manifest.json"
    if not manifest_path.exists():
        return []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    images: list[dict[str, str]] = []
    for filename, meta in manifest.items():
        images.append(
            {
                "filename": filename,
                "title_zh": str(meta.get("title_zh") or meta.get("title") or filename),
                "agency": str(meta.get("agency") or ""),
                "year": str(meta["year"]) if meta.get("year") is not None else "",
            }
        )
    return images


def build_inventory_hits() -> list[dict[str, Any]]:
    """Synthetic retrieval hits describing corpus scope (no vector search)."""
    declassified = _list_declassified_docs()
    alien_sections = _load_alien_race_sections()
    graph_races = _list_graph_alien_races()
    opinion_people = _list_opinion_entities()
    images = _list_multimodal_images()

    declassified_lines = [
        f"- {d['title']} (`{d['doc_id']}`)" for d in declassified[:40]
    ]
    if len(declassified) > 40:
        declassified_lines.append(f"- … 共 {len(declassified)} 份解密文档")

    race_names = alien_sections or graph_races
    race_lines = [f"- {name}" for name in race_names]

    image_lines = [
        (
            f"- {img['title_zh']} ({img['agency']}, {img['year']})"
            if img.get("agency") and img.get("year")
            else (
                f"- {img['title_zh']} ({img['agency']})"
                if img.get("agency")
                else (
                    f"- {img['title_zh']} ({img['year']})"
                    if img.get("year")
                    else f"- {img['title_zh']}"
                )
            )
        )
        for img in images
    ]

    hits: list[dict[str, Any]] = [
        {
            "text": (
                "【官方解密语料 declassified】\n"
                f"共收录约 {len(declassified)} 份解密/官方文档，主要包括：\n"
                + "\n".join(declassified_lines)
            ),
            "source": "corpus_inventory",
            "doc_id": "inventory_declassified",
            "corpus": "declassified",
            "score": 1.0,
            "rerank_score": 1.0,
        },
        {
            "text": (
                "【观点/流派语料 opinion】\n"
                f"观点人物/频道：{', '.join(opinion_people) or '（无）'}\n"
                f"外星人种族/文明条目（来自 aliens.md 与图谱种子，属观点/二手来源，非官方证实）：\n"
                + "\n".join(race_lines)
            ),
            "source": "corpus_inventory",
            "doc_id": "inventory_opinion",
            "corpus": "opinion",
            "score": 1.0,
            "rerank_score": 1.0,
        },
    ]

    if images:
        hits.append(
            {
                "text": (
                    "【多模态官方图片 multimodal】\n"
                    f"共 {len(images)} 张战争部/NASA 等官方 UAP 解密图片：\n"
                    + "\n".join(image_lines)
                ),
                "source": "corpus_inventory",
                "doc_id": "inventory_multimodal",
                "corpus": "corpus_meta",
                "score": 1.0,
                "rerank_score": 1.0,
            }
        )

    return hits
