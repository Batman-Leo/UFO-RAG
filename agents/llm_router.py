"""LLM function-calling router: maps user queries to retrieval tools."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Literal

from agents.multimodal_constraints import MultimodalConstraints, apply_mm_constraints_to_tasks
from agents.state import IntentType, SubTask
from config.settings import settings

logger = logging.getLogger(__name__)

RouteMethod = Literal["fast", "llm", "rules"]

ROUTER_SYSTEM_PROMPT = """你是 UFO RAG 系统的检索路由器。你的唯一职责是根据用户问题选择一条或多条检索工具，不要回答用户问题本身。

## 语料分层
1. search_declassified — 国务院/战争部/DoW/NASA 等官方解密 PDF（事实核查）
2. search_opinion — 巴夏(bashar/Darryl Anka)讲座、aliens.md 外星人种族汇编（观点/流派，非官方证实）
3. search_multimodal — 官方 UAP 图片库（CLIP 视觉检索）；用户问照片、图片、图像、形状、官方 UAP 摄影时使用
4. graph_query — 知识图谱：文档与实体关联、哪份文件提到某事件、图谱节点
5. corpus_inventory — 仅用于询问**系统本身**的收录范围/清单（如「你有哪些文档」「知识库有几份 opinion」），不用于查询某文档具体内容

## 路由原则
- 问解密文件/电报/事件事实/证词内容 → search_declassified
- 问 bashar/巴夏/aliens/小灰人/爬虫族/北欧型/霍普金斯维尔等观点条目 → search_opinion
- 问官方 UAP **图片/照片/图像** → search_multimodal（可与 search_declassified 同时调用）
- 用户明确说**不要图片/别展示照片/只要文字**，或**不要阿波罗/Apollo 类图片** → **勿调用** search_multimodal
- 官方解密 vs 观点/巴夏 **对比/差异** → 同时 search_declassified + search_opinion
- 「在语料中如何介绍/描述 X」若 X 是 bashar/aliens/种族 → search_opinion，**不是** corpus_inventory
- 「你包含哪些/系统收录哪些/数据库有多少份」→ corpus_inventory
- 「哪些文件与 X 相关/对应哪份文档/图谱节点」→ graph_query
- 每个工具必须提供 query：简短检索语句，保留专名（文档名、事件名、种族名），可去掉礼貌用语

## 多工具
可同时调用多个工具。对比类问题务必同时检索 declassified 与 opinion。"""

ROUTER_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_declassified",
            "description": "向量检索官方解密 PDF 语料（国务院电报、DoW 邮件、NASA 汇报、Western US 证词等）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "面向 declassified 语料的检索 query，保留专名与关键词。",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_opinion",
            "description": "向量检索观点/流派语料（bashar 讲座、aliens.md 种族条目）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "面向 opinion 语料的检索 query。",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_multimodal",
            "description": "CLIP 检索官方 UAP 图片（Apollo 任务摄影、Western US Orbs、composite sketch 等）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "面向图片库的检索 query，可含形状/任务/机构名。",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_query",
            "description": "FalkorDB 知识图谱：查文档-实体关联、哪份文件提到某话题。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "图谱查询语句，保留实体与事件名。",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "corpus_inventory",
            "description": "返回系统静态语料清单（收录文档列表、语料类型统计），不做向量检索。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "用户原始清单类问题（可选，用于日志）。",
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]

_TOOL_TO_TASK: dict[str, tuple[str, str]] = {
    "search_declassified": ("vector_search", "declassified"),
    "search_opinion": ("vector_search", "opinion"),
    "search_multimodal": ("multimodal_search", "all"),
    "graph_query": ("graph_query", "all"),
    "corpus_inventory": ("corpus_inventory", "all"),
}

_TOOL_SUFFIX: dict[str, str] = {
    "search_declassified": "dc",
    "search_opinion": "op",
    "search_multimodal": "mm",
    "graph_query": "gq",
}


@dataclass
class RouteDecision:
    intent_type: IntentType
    reasoning: str
    sub_tasks: list[SubTask]
    route_method: RouteMethod
    tool_names: list[str] = field(default_factory=list)


def llm_routing_available() -> bool:
    return bool(settings.router_llm_enabled and settings.llm_api_key)


def _openai_client():
    from openai import OpenAI

    kwargs: dict[str, Any] = {
        "api_key": settings.llm_api_key,
        "timeout": settings.router_llm_timeout_sec,
    }
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return OpenAI(**kwargs)


def _build_router_messages(
    query: str,
    *,
    user_query: str | None,
    chat_history: list[dict] | None,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
    ]
    for turn in (chat_history or [])[-4:]:
        role = turn.get("role", "")
        content = (turn.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    display = user_query or query
    if query.strip() != display.strip():
        messages.append(
            {
                "role": "user",
                "content": (
                    f"用户问题：{display}\n\n"
                    f"检索用 query（含上下文扩展）：{query}\n\n"
                    "请选择检索工具。"
                ),
            }
        )
    else:
        messages.append({"role": "user", "content": f"用户问题：{display}\n\n请选择检索工具。"})
    return messages


def _parse_tool_arguments(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        logger.warning("Router tool arguments JSON parse failed: %s", raw[:200])
        return {}


def _intent_from_tools(tool_names: list[str]) -> IntentType:
    names = set(tool_names)
    if "corpus_inventory" in names:
        return "corpus_meta"
    if "search_declassified" in names and "search_opinion" in names:
        return "hybrid"
    if names == {"search_multimodal"} or (
        names == {"search_multimodal", "search_declassified"}
    ):
        if "search_declassified" not in names:
            return "multimodal"
    if "search_multimodal" in names and len(names) == 1:
        return "multimodal"
    if "graph_query" in names and len(names) == 1:
        return "graph_query"
    if "search_opinion" in names and "search_declassified" not in names:
        if "search_multimodal" in names:
            return "opinion"
        return "opinion"
    if "search_declassified" in names:
        if "search_multimodal" in names or "graph_query" in names:
            return "fact_check"
        return "fact_check"
    if "graph_query" in names:
        return "graph_query"
    return "fact_check"


def build_sub_tasks_from_tool_calls(
    tool_calls: list[Any],
    *,
    fallback_query: str,
) -> tuple[list[SubTask], list[str]]:
    """Convert OpenAI tool_calls into SubTask list."""
    import uuid

    top_k = settings.rerank_top_k
    vector_params = {
        "top_k": top_k,
        "use_reranker": settings.reranker_enabled,
    }
    hybrid_vector_params = {
        "top_k": settings.retrieval_top_k,
        "use_reranker": False,
    }
    multimodal_params = {"top_k": settings.multimodal_top_k}

    seen: set[str] = set()
    tasks: list[SubTask] = []
    names: list[str] = []

    for call in tool_calls:
        fn = getattr(call, "function", None) or call.get("function")
        if fn is None:
            continue
        name = getattr(fn, "name", None) or fn.get("name")
        if not name or name not in _TOOL_TO_TASK or name in seen:
            continue
        seen.add(name)
        names.append(name)

        raw_args = getattr(fn, "arguments", None) or fn.get("arguments")
        args = _parse_tool_arguments(raw_args)
        task_query = str(args.get("query") or fallback_query).strip() or fallback_query

        task_type, corpus = _TOOL_TO_TASK[name]
        if task_type == "corpus_inventory":
            params: dict[str, Any] = {}
        elif task_type == "multimodal_search":
            params = dict(multimodal_params)
        else:
            params = dict(vector_params)

        suffix = _TOOL_SUFFIX.get(name, "")
        task_id = f"t_{uuid.uuid4().hex[:8]}"
        if suffix:
            task_id = f"{task_id}_{suffix}"

        tasks.append(
            SubTask(
                task_id=task_id,
                task_type=task_type,  # type: ignore[arg-type]
                corpus=corpus,  # type: ignore[arg-type]
                query=task_query,
                params=params,
            )
        )

    # Hybrid (both corpora): ANN@retrieval_top_k, unified rerank later in merge.
    if "search_declassified" in names and "search_opinion" in names:
        for task in tasks:
            if task["task_type"] == "vector_search":
                task["params"] = dict(hybrid_vector_params)

    return tasks, names


def route_with_llm(
    query: str,
    *,
    user_query: str | None = None,
    chat_history: list[dict] | None = None,
    multimodal_constraints: MultimodalConstraints | None = None,
) -> RouteDecision:
    """Call LLM with function tools; raises on failure or empty tool selection."""
    client = _openai_client()
    messages = _build_router_messages(
        query,
        user_query=user_query,
        chat_history=chat_history,
    )
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        tools=ROUTER_TOOLS,
        tool_choice="required",
        temperature=settings.router_llm_temperature,
    )
    message = response.choices[0].message
    tool_calls = message.tool_calls or []
    if not tool_calls:
        raise RuntimeError("LLM router returned no tool_calls")

    sub_tasks, tool_names = build_sub_tasks_from_tool_calls(
        tool_calls,
        fallback_query=query,
    )
    sub_tasks = apply_mm_constraints_to_tasks(sub_tasks, multimodal_constraints)
    tool_names = [
        name
        for name in tool_names
        if not (
            multimodal_constraints
            and multimodal_constraints.suppress_all
            and name == "search_multimodal"
        )
    ]
    if not sub_tasks:
        raise RuntimeError("LLM router tool_calls did not map to any sub_tasks")

    intent = _intent_from_tools(tool_names)
    reasoning = (message.content or "").strip()
    if not reasoning:
        reasoning = f"LLM 选择工具: {', '.join(tool_names)}"
    else:
        reasoning = f"LLM 路由: {reasoning} [tools={', '.join(tool_names)}]"

    return RouteDecision(
        intent_type=intent,
        reasoning=reasoning,
        sub_tasks=sub_tasks,
        route_method="llm",
        tool_names=tool_names,
    )
