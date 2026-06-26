from __future__ import annotations

from pathlib import Path
from typing import Any

import chainlit as cl

from agents.multimodal_constraints import MultimodalConstraints
from config.settings import settings
from frontend.message_helpers import as_top_level_message
from rag.text_clean import strip_display_noise


def _resolve_asset_path(asset_url: str | None) -> Path | None:
    if not asset_url:
        return None
    path = Path(asset_url)
    if not path.is_absolute():
        path = settings.project_root / path
    return path if path.is_file() else None


def is_multimodal_image_hit(hit: dict[str, Any]) -> bool:
    """CLIP image search results only — not corpus inventory text blocks."""
    if hit.get("corpus") != "multimodal":
        return False
    if not hit.get("asset_url"):
        return False
    doc_id = str(hit.get("doc_id") or "")
    if doc_id.startswith("inventory_"):
        return False
    return True


def split_hits(hits: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    multimodal_hits = [h for h in hits if is_multimodal_image_hit(h)]
    text_hits = [h for h in hits if h not in multimodal_hits]
    return text_hits, multimodal_hits


def has_multimodal_hits(hits: list[dict[str, Any]]) -> bool:
    return any(is_multimodal_image_hit(h) for h in hits)


def should_show_multimodal_block(
    hits: list[dict[str, Any]],
    intent_type: str | None,
    query: str,
    constraints: MultimodalConstraints | None = None,
) -> bool:
    """Only surface image cards when the user likely asked for images."""
    if constraints is not None and constraints.suppress_all:
        return False
    if not has_multimodal_hits(hits):
        return False
    if intent_type in ("multimodal", "hybrid"):
        return True
    if intent_type == "fact_check":
        from agents.router import query_mentions_images

        return query_mentions_images(query)
    return False


def is_pure_multimodal(hits: list[dict[str, Any]], intent_type: str | None) -> bool:
    if intent_type == "multimodal":
        return True
    text_hits, multimodal_hits = split_hits(hits)
    return bool(multimodal_hits) and not text_hits


def multimodal_intro(query: str, citations: list[dict[str, Any]]) -> str:
    image_cites = [c for c in citations if c.get("corpus") == "multimodal"]
    if not image_cites:
        return (
            f"未在战争部官方图片库中找到与「{query}」匹配的图片。"
            "（例如：当前语料无雪茄形官方图，可尝试「椭圆形」「阿波罗12」等关键词。）"
        )
    return (
        f"以下 **{len(image_cites)}** 张图片与「{query}」最相关（战争部官方解密素材）。"
        "每张下方直接展示配图与 war.gov 来源链接。"
    )


def format_multimodal_pair_markdown(cite: dict[str, Any]) -> str:
    title = cite.get("title_zh") or cite.get("title") or cite.get("source") or "UAP 图片"
    badge = cite.get("badge", "")
    desc = cite.get("description_zh") or cite.get("excerpt") or ""
    desc = strip_display_noise(desc)
    if "\n\n" in desc:
        parts = desc.split("\n\n")
        desc = parts[-1] if parts else desc

    lines = [f"**{cite['index']}. {title}** {badge}", "", desc.strip()]
    if cite.get("source_url"):
        lines.extend(["", f"📎 [查看 war.gov 官方解密文件]({cite['source_url']})"])
    return "\n".join(lines)


async def send_multimodal_pairs(citations: list[dict[str, Any]]) -> None:
    for cite in citations:
        if cite.get("corpus") != "multimodal":
            continue
        elements: list[cl.Element] = []
        img_path = _resolve_asset_path(cite.get("asset_url"))
        if img_path:
            elements.append(
                cl.Image(
                    path=str(img_path),
                    display="inline",
                    name=cite.get("title_zh") or cite.get("title") or "",
                )
            )
        await as_top_level_message(
            cl.Message(
                content=format_multimodal_pair_markdown(cite),
                elements=elements,
            )
        ).send()
