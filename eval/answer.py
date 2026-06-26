from __future__ import annotations

import asyncio
from typing import Any

from config.settings import settings
from rag.citations import build_citations, format_context_block
from rag.generator import SYSTEM_PROMPT


def _has_llm() -> bool:
    return bool(settings.llm_api_key)


def _client():
    from openai import OpenAI

    kwargs: dict[str, str] = {"api_key": settings.llm_api_key}
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return OpenAI(**kwargs)


def generate_answer_sync(
    question: str,
    hits: list[dict[str, Any]],
    *,
    intent_type: str | None = None,
) -> str:
    citations = build_citations(hits)
    if not _has_llm():
        from rag.citations import format_extractive_answer

        return format_extractive_answer(question, citations)

    context = format_context_block(hits)
    if hits and hits[0].get("doc_id") == "full_corpus":
        context = hits[0].get("text", "")

    intent_hint = f"\n意图类型: {intent_type}" if intent_type else ""
    user_prompt = f"""用户问题：{question}{intent_hint}

检索上下文：
{context}

请用中文回答，并在正文中标注引用编号 [1][2]...。"""

    client = _client()
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    return (response.choices[0].message.content or "").strip()


async def generate_answer_async(
    question: str,
    hits: list[dict[str, Any]],
    *,
    intent_type: str | None = None,
) -> str:
    return await asyncio.to_thread(
        generate_answer_sync, question, hits, intent_type=intent_type
    )
