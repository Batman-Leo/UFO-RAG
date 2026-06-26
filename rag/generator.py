from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from config.settings import settings
from rag.citations import format_context_block, format_extractive_answer


SYSTEM_PROMPT = """你是 UFO/解密档案与外星文明信息混合检索问答助手。
根据提供的检索上下文用中文回答问题，并遵守以下规则：
1. 只使用上下文中的信息，不要编造。
2. 在正文中用 [1][2] 标注引用编号。
3. 引用 opinion 来源时在句末括号标注「观点/流派」，不可当作官方事实。
4. 若官方解密与观点语料说法不同，分列说明；冲突时以官方解密为准。
5. 若上下文不足以回答，请明确说明。
6. 本系统具备图片展示能力：相关图片由界面单独渲染。禁止说「无法显示/生成/传输图片」或自称「纯文本 RAG 助手」。
7. 不要输出「交叉验证备注」「本回答包含 N 条来源」等元信息统计。
8. 可参考上方对话历史理解指代与追问。"""


def _has_llm() -> bool:
    return bool(settings.llm_api_key)


def _llm_client():
    from openai import AsyncOpenAI

    kwargs: dict[str, str] = {"api_key": settings.llm_api_key}
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return AsyncOpenAI(**kwargs)


async def stream_answer(
    query: str,
    hits: list[dict[str, Any]],
    citations: list[dict[str, Any]],
    *,
    intent_type: str | None = None,
    chat_history: list[dict[str, str]] | None = None,
) -> AsyncIterator[str]:
    if not _has_llm():
        yield format_extractive_answer(query, citations)
        return

    client = _llm_client()
    context = format_context_block(hits)
    intent_hint = f"\n意图类型: {intent_type}" if intent_type else ""
    user_prompt = f"""用户问题：{query}{intent_hint}

检索上下文：
{context}

请用中文回答，并在正文中标注引用编号 [1][2]...。
若同时涉及官方解密与观点语料，请分列说明，但不要输出来源统计或交叉验证章节。"""

    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (chat_history or [])[-6:]:
        role = turn.get("role", "")
        content = turn.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_prompt})

    stream = await client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=0.2,
        stream=True,
    )
    async for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
