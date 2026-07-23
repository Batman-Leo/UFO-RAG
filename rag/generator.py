from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from config.settings import settings
from rag.citations import format_context_block, format_extractive_answer


SYSTEM_PROMPT = """你是 UFO/解密档案与外星文明信息混合检索问答助手。
根据提供的检索上下文用中文回答问题，并遵守以下规则：
1. 只使用上下文中的信息，不要编造。
2. 在正文中用 [1][2] 标注引用编号，不要在正文中另外标注来源类型或可信度。
3. 【语料类型 vs 文档内立场 — 严禁混淆】
   - 每条上下文末尾的 [官方解密] / [观点/流派] 表示**文档所属语料库**，不是文中句子的「是否像观点」。
   - [官方解密] = 国务院/FBI/NASA/战争部等政府解密文档。即使备忘录作者写的是个人推测（如「温顺的化学火星人」），来源仍是**官方解密文档**，必须说「官方解密文档中的作者个人推测/假设」，**禁止**称作「观点语料」「观点/流派语料」。
   - [观点/流派] = 仅指 bashar 讲座、aliens.md 等非官方汇编。只有这类来源才可称为「观点语料」。
4. 若官方解密与观点语料说法不同，分列说明；冲突时以官方解密为准。
5. 若上下文不足以回答，请明确说明。
6. 本系统具备图片展示能力：相关图片由界面单独渲染。禁止说「无法显示/生成/传输图片」或自称「纯文本 RAG 助手」。
7. 不要输出「交叉验证备注」「本回答包含 N 条来源」等元信息统计。
8. 可参考上方对话历史理解指代与追问。
9. 【时间先后 — 强制】若用户问「之前/之后/before/after」某事件：必须按事件实际发生年份判断。
   - 例如罗斯威尔事件 = 1947 年；「之前」只能答年份 < 1947 的事件。
   - 禁止把 1948、1949 等更晚年份的事件说成发生在罗斯威尔之前。
   - 文档成文/会议召开年份 ≠ 文中讨论的历史事件年份；以事件本身年份为准。
   - 优先使用上下文中「图谱时间线事件」条目（含明确年份）。"""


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

    from agents.temporal import parse_temporal_constraint

    client = _llm_client()
    context = format_context_block(hits)
    intent_hint = f"\n意图类型: {intent_type}" if intent_type else ""
    temporal = parse_temporal_constraint(query)
    temporal_hint = f"\n{temporal.prompt_hint()}" if temporal is not None else ""
    user_prompt = f"""用户问题：{query}{intent_hint}{temporal_hint}

检索上下文（方括号标签=语料库类型，不是「文中是否像观点」）：
{context}

请用中文回答，并在正文中标注引用编号 [1][2]...。
若同时涉及官方解密与观点语料，请分列说明；引用 [官方解密] 时即使内容为个人推测，也须标明为官方解密文档，勿称作观点语料。
不要输出来源统计或交叉验证章节。
若存在时间约束，答案中的事件年份必须满足该约束。"""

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
