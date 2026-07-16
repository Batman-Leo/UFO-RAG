from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any

from rag.source_links import resolve_hit_source_url
from rag.text_clean import strip_display_noise

CONFIDENCE_COLORS = {
    "高可信度": "#22c55e",
    "中可信度": "#3b82f6",
    "观点/流派": "#f97316",
    "未验证": "#9ca3af",
}

CONFIDENCE_BADGE = {
    "高可信度": "🟢",
    "中可信度": "🔵",
    "观点/流派": "🟠",
    "未验证": "⚪",
}


class ConfidenceLevel(str, Enum):
    HIGH = "高可信度"
    MEDIUM = "中可信度"
    OPINION = "观点/流派"
    UNVERIFIED = "未验证"


def confidence_for_corpus(corpus: str | None) -> str:
    return confidence_for_hit({"corpus": corpus}).value


def confidence_for_hit(hit: dict[str, Any]) -> ConfidenceLevel:
    """P4 可信度分配规则。"""
    corpus = hit.get("corpus")
    source = str(hit.get("source") or "").lower()

    if corpus == "opinion":
        return ConfidenceLevel.OPINION

    if corpus == "multimodal":
        if hit.get("source_corpus") == "declassified" or hit.get("agency"):
            return ConfidenceLevel.HIGH
        return ConfidenceLevel.UNVERIFIED

    if corpus == "graph":
        return ConfidenceLevel.UNVERIFIED

    if corpus == "declassified":
        if hit.get("has_redactions"):
            return ConfidenceLevel.HIGH  # 仍高可信，但会有涂黑备注
        if any(k in source for k in ("hearing", "congress", "国会")):
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.HIGH

    return ConfidenceLevel.UNVERIFIED


def build_citations(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    for index, hit in enumerate(hits, start=1):
        corpus = hit.get("corpus")
        page = hit.get("page")
        asset_url = hit.get("asset_url")
        if corpus == "multimodal" and asset_url:
            locator = Path(asset_url).stem
            if hit.get("agency") and hit.get("title"):
                source = f"{hit['agency']} · {hit['title']}"
            elif hit.get("title"):
                source = str(hit["title"])
            else:
                source = Path(asset_url).name
        else:
            source = hit.get("source") or "unknown"
            locator = f"p.{page}" if page is not None else "—"
        confidence = confidence_for_hit(hit).value
        source_url = resolve_hit_source_url(hit)
        excerpt = strip_display_noise(hit.get("text", "") or "")
        citations.append(
            {
                "index": index,
                "source": source,
                "locator": locator,
                "page": page,
                "doc_id": hit.get("doc_id"),
                "corpus": corpus,
                "excerpt": excerpt,
                "score": hit.get("rerank_score", hit.get("score")),
                "confidence": confidence,
                "color": CONFIDENCE_COLORS.get(confidence, CONFIDENCE_COLORS["未验证"]),
                "badge": CONFIDENCE_BADGE.get(confidence, "⚪"),
                "has_redactions": hit.get("has_redactions", False),
                "asset_url": asset_url,
                "title": hit.get("title"),
                "title_zh": hit.get("title_zh"),
                "description_zh": hit.get("description_zh"),
                "agency": hit.get("agency"),
                "source_url": source_url,
            }
        )
    return citations


_CORPUS_SOURCE_TAG: dict[str, str] = {
    "declassified": "官方解密",
    "opinion": "观点/流派",
    "graph": "知识图谱",
    "multimodal": "官方解密",
}


_CONTEXT_TAG_LEGEND = (
    "【来源标签说明】标签表示文档所属语料库，不是文中句子的立场：\n"
    "- [官方解密]：政府/官方解密文档（国务院、FBI、NASA、战争部等）。"
    "即使文中含作者个人推测，仍属官方解密来源，禁止称作「观点语料」。\n"
    "- [观点/流派]：仅 bashar / aliens.md 等非官方观点汇编语料。"
)


def format_context_block(hits: list[dict[str, Any]]) -> str:
    """Build context block for the LLM.

    Source tags are derived strictly from the corpus field — never from the
    content of the text.  This prevents the LLM from confusing "someone
    expressed an opinion inside a declassified cable" with "opinion corpus".
    """
    blocks: list[str] = []
    for index, hit in enumerate(hits, start=1):
        if hit.get("corpus") == "multimodal":
            title = hit.get("title_zh") or hit.get("title") or "UAP 图片"
            agency = hit.get("agency") or ""
            text = strip_display_noise(hit.get("text") or hit.get("description_zh") or "")
            tag = (
                "官方解密"
                if hit.get("source_corpus") == "declassified" or hit.get("agency")
                else "多模态"
            )
            agency_line = f"来源: {agency}\n" if agency else ""
            blocks.append(f"[{index}] ({title}) [{tag}]\n{agency_line}{text}")
            continue
        source = hit.get("source", "unknown")
        page = hit.get("page")
        page_str = f" p.{page}" if page is not None else ""
        corpus = hit.get("corpus", "")
        source_tag = _CORPUS_SOURCE_TAG.get(corpus, "未知来源")
        text = strip_display_noise(hit.get("text", "") or "")
        blocks.append(f"[{index}] ({source}{page_str}) [{source_tag}]\n{text}")
    body = "\n\n---\n\n".join(blocks)
    if not body:
        return body
    return f"{_CONTEXT_TAG_LEGEND}\n\n{body}"


def format_extractive_answer(query: str, citations: list[dict[str, Any]]) -> str:
    if not citations:
        return "未在语料库中找到与问题相关的内容。请尝试换种问法，或先入库更多 PDF/文本。"

    lines = [f"以下是与「{query}」最相关的检索结果（带引用编号）：\n"]
    for cite in citations:
        lines.append(
            f"[{cite['index']}] **{cite['source']}** {cite['locator']} "
            f"— *{cite['confidence']}*\n\n{cite['excerpt']}\n"
        )
    lines.append(
        "\n---\n*当前为 extractive 模式（未配置 LLM API Key）。"
        "在 `.env` 中设置 `OPENAI_API_KEY` 后可获得合成回答。*"
    )
    return "\n".join(lines)
