from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import chainlit as cl

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import frontend.chainlit_persistence  # noqa: F401,E402 — registers @data_layer, auth, startup

from agents.graph import run_agent_pipeline
from agents.multimodal_constraints import (
    MultimodalConstraints,
    filter_multimodal_hits,
    merge_constraints,
    parse_multimodal_constraints,
)
from agents.router import classify_intent
from config.settings import settings
from frontend.message_helpers import as_top_level_message
from frontend.components.citation_inline import inject_citation_superscripts
from frontend.components.multimodal_display import (
    format_multimodal_pair_markdown,
    is_pure_multimodal,
    multimodal_intro,
    send_multimodal_pairs,
    should_show_multimodal_block,
    split_hits,
)
from frontend.session_memory import (
    MAX_HISTORY_TURNS,
    SESSION_KEY_CHAT_HISTORY,
    SESSION_KEY_MM_CONSTRAINTS,
    constraints_from_history,
    history_from_thread,
    init_session_defaults,
)
from rag.answer_guard import strip_image_denial
from rag.citations import build_citations
from rag.generator import stream_answer
from retrieval.health import check_qdrant, format_dependency_error

_warmup_started = False


def _empty_response_message(query: str, intent_type: str | None, trajectory: list[dict]) -> str:
    retrieval_step = next(
        (s for s in trajectory if s.get("agent") == "Retrieval Specialist"),
        None,
    )
    details = (retrieval_step or {}).get("details") or {}
    task_summaries = details.get("task_summaries") or []
    task_line = "；".join(task_summaries) if task_summaries else "无检索子任务"

    if intent_type == "multimodal":
        return multimodal_intro(query, [])

    if intent_type == "graph_query":
        return (
            f"图谱未命中与「{query}」相关的文档或关系。\n\n"
            f"检索摘要：{task_line}\n\n"
            "可能原因：实体不在种子图谱中、FalkorDB 未启动，或问法需包含图谱中的实体名。"
            "可改用普通文本问法，或运行 `python scripts/seed_graph.py`。"
        )

    return (
        f"未找到与「{query}」相关的检索结果（**不等于**语料库为空）。\n\n"
        f"意图：`{intent_type or 'unknown'}` · 检索摘要：{task_line}\n\n"
        "常见原因：\n"
        "- **图片类**：形状/任务过滤后无匹配（如「雪茄形」当前无官方图）\n"
        "- **图谱类**：实体未入库或 FalkorDB 未连接\n"
        "- **首次文本检索**：正在加载 BGE 向量模型（约 10–30 秒），请稍候\n\n"
        "若持续无结果，可检查 Qdrant：`python scripts/search.py \"测试\"`"
    )


def _format_trajectory_details(details: dict) -> str:
    return f"```json\n{json.dumps(details, ensure_ascii=False, indent=2)}\n```"


def _warmup_models() -> None:
    """Preload embedding; local reranker only when backend=local."""
    try:
        from etl.embedder import get_embedding_model

        get_embedding_model()
        if settings.reranker_enabled:
            from retrieval.reranker import warmup_reranker

            warmup_reranker()
    except Exception:
        pass


def _ensure_warmup_background() -> None:
    global _warmup_started
    if _warmup_started:
        return
    _warmup_started = True
    asyncio.create_task(asyncio.to_thread(_warmup_models))


def _session_constraints() -> MultimodalConstraints:
    raw = cl.user_session.get(SESSION_KEY_MM_CONSTRAINTS)
    return MultimodalConstraints.from_dict(raw if isinstance(raw, dict) else None)


def _set_session_constraints(constraints: MultimodalConstraints) -> None:
    cl.user_session.set(SESSION_KEY_MM_CONSTRAINTS, constraints.to_dict())


@cl.on_chat_start
async def on_chat_start() -> None:
    defaults = init_session_defaults()
    cl.user_session.set(SESSION_KEY_CHAT_HISTORY, defaults[SESSION_KEY_CHAT_HISTORY])
    cl.user_session.set(SESSION_KEY_MM_CONSTRAINTS, defaults[SESSION_KEY_MM_CONSTRAINTS])
    _ensure_warmup_background()

    welcome = (
        "**基于多模态 GraphRAG 的 UFO 解密档案与外星文明信息混合检索系统**\n\n"
        "可直接提问。"
    )
    qdrant_ok, _ = await asyncio.to_thread(check_qdrant)
    if not qdrant_ok:
        welcome += (
            "\n\n---\n"
            "**Qdrant 未连接**：请先执行 `docker compose up -d qdrant` 后再进行向量检索。"
        )
    await as_top_level_message(cl.Message(content=welcome)).send()


@cl.on_chat_resume
async def on_chat_resume(thread: dict) -> None:
    history = history_from_thread(thread)
    cl.user_session.set(SESSION_KEY_CHAT_HISTORY, history)
    cl.user_session.set(SESSION_KEY_MM_CONSTRAINTS, constraints_from_history(history).to_dict())
    _ensure_warmup_background()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    query = message.content.strip()
    if not query:
        await as_top_level_message(cl.Message(content="请输入问题。")).send()
        return

    intent_type_probe, _ = classify_intent(query)
    if intent_type_probe != "corpus_meta":
        qdrant_ok, detail = await asyncio.to_thread(check_qdrant)
        if not qdrant_ok:
            await as_top_level_message(cl.Message(content=format_dependency_error(detail=detail))).send()
            return

    history: list[dict] = cl.user_session.get(SESSION_KEY_CHAT_HISTORY) or []
    session_mm = _session_constraints()
    turn_mm = parse_multimodal_constraints(query, history)
    merged_mm = merge_constraints(session_mm, turn_mm)
    _set_session_constraints(merged_mm)

    state = await asyncio.to_thread(
        run_agent_pipeline,
        query,
        history,
        merged_mm,
    )

    for step in state.get("trajectory", []):
        async with cl.Step(name=step["agent"], type="run") as agent_step:
            agent_step.input = step["input_summary"]
            agent_step.output = (
                f"{step['output_summary']} ({step['duration_ms']} ms)\n\n"
                f"{_format_trajectory_details(step.get('details', {}))}"
            )

    hits = state.get("hits", [])
    intent_type = state.get("intent_type")
    trajectory = state.get("trajectory", [])
    assistant_reply = ""

    if not hits:
        assistant_reply = _empty_response_message(query, intent_type, trajectory)
        await as_top_level_message(cl.Message(content=assistant_reply)).send()
    else:
        text_hits, multimodal_hits = split_hits(hits)
        multimodal_hits = filter_multimodal_hits(multimodal_hits, merged_mm)
        filtered_hits = text_hits + multimodal_hits

        if should_show_multimodal_block(filtered_hits, intent_type, query, merged_mm):
            mm_citations = build_citations(multimodal_hits)
            image_cites = [
                c
                for c in mm_citations
                if c.get("corpus") == "multimodal" and c.get("asset_url")
            ]
            if image_cites:
                await send_multimodal_pairs(image_cites)
                if is_pure_multimodal(filtered_hits, intent_type):
                    assistant_reply = "\n\n".join(
                        format_multimodal_pair_markdown(c) for c in image_cites
                    )
            elif is_pure_multimodal(filtered_hits, intent_type):
                no_img_msg = multimodal_intro(query, mm_citations)
                assistant_reply = no_img_msg
                await as_top_level_message(cl.Message(content=no_img_msg)).send()

        if text_hits and not is_pure_multimodal(filtered_hits, intent_type):
            citations_raw = build_citations(text_hits)
            msg = as_top_level_message(cl.Message(content=""))
            await msg.send()

            async for token in stream_answer(
                query,
                text_hits,
                citations_raw,
                intent_type=intent_type,
                chat_history=history,
            ):
                await msg.stream_token(token)

            final = strip_image_denial(msg.content)
            final = inject_citation_superscripts(final, citations_raw)
            msg.content = final
            await msg.update()
            assistant_reply = (
                f"{assistant_reply}\n\n{final}".strip()
                if assistant_reply
                else final
            )

            if not settings.llm_api_key:
                hint = (
                    "提示：未配置 LLM API Key，当前为 **extractive 模式**。"
                    "在 `.env` 中设置 `DEEPSEEK_API_KEY` 或 `OPENAI_API_KEY`。"
                )
                await as_top_level_message(cl.Message(content=hint)).send()

    history.append({"role": "user", "content": query})
    history.append(
        {
            "role": "assistant",
            "content": assistant_reply or "（无文本回复）",
        }
    )
    cl.user_session.set(SESSION_KEY_CHAT_HISTORY, history[-MAX_HISTORY_TURNS:])
