from __future__ import annotations

import logging
import re
import time
import uuid

from agents.entities import detect_opinion_entity, opinion_entity_aliases
from agents.llm_router import RouteDecision, llm_routing_available, route_with_llm
from agents.multimodal_constraints import (
    MultimodalConstraints,
    apply_mm_constraints_to_tasks,
    mm_task_params,
    should_run_multimodal_search,
)
from agents.state import AgentState, IntentType, SubTask, TrajectoryStep
from agents.temporal import parse_temporal_constraint
from config.settings import settings

logger = logging.getLogger(__name__)

FACT_CHECK_PATTERNS = (
    "解密",
    "战争部",
    "国防部",
    "dod",
    "declassified",
    "official",
    "foia",
    "国会",
    "听证会",
    "nasa",
    "海军",
    "空军",
    "pdf",
    "官方",
)
OPINION_PATTERNS = (
    "巴夏",
    "bashar",
    "通灵",
    "预言",
    "灵性",
    "意识",
    "高我",
    "开放接触",
    "2026",
    "2027",
    *opinion_entity_aliases(),
)
MULTIMODAL_PATTERNS = (
    "照片",
    "图片",
    "图像",
    "视频",
    "录像",
    "看起来",
    "形状",
    "photo",
    "image",
    "video",
)
STRONG_MULTIMODAL_PATTERNS = (
    "官方 uap 图",
    "官方uap图",
    "uap 图",
    "uap图",
    "配图",
    "椭球",
    "雪茄形",
    "雪茄状",
)
# Bare 照片/图片/图像 alone is too broad (e.g. 「有多少照片」); use regexes below.
STRONG_GRAPH_PATTERNS = (
    "哪些文件",
    "哪些文档",
    "哪些解密",
    "关联哪些",
    "关联了哪些",
    "对应哪",
    "对应哪些",
    "在哪份",
    "涉及哪些文档",
    "被哪些",
    "提及",
    "同时提到",
    "同时出现",
)
GRAPH_PATTERNS = (
    "哪些文件",
    "同时提到",
    "关联",
    "关系",
    "之间",
    "图谱",
    "graph",
    "对应哪",
    "对应什么",
    "对应哪些",
    "在哪份",
    "涉及哪些文档",
    "已入库",
)
HYBRID_PATTERNS = (
    "差异",
    "对比",
    "不同",
    "官方说法",
    "巴夏说法",
    "vs",
    "versus",
    "有何不同",
    "如何对照",
    "是否一致",
)
META_LIST_SCOPE_PATTERNS = (
    "包含哪些",
    "涵盖哪些",
    "收录哪些",
    "列举",
    "清单",
    "目录",
)
META_SCOPE_PREFIX = re.compile(
    r"^(你|系统|知识库|数据库|本系统|这套|本库|语料库)"
)
HIGH_CONFIDENCE_CORPUS_PHRASES = (
    "你包含了哪些",
    "你有哪些",
    "系统收录了哪些",
    "知识库里有哪些语料类型",
    "知识库里有哪些",
    "数据库里有多少份",
    "你能回答什么类型",
    "你能回答什么",
)
DOCUMENT_CONTENT_MARKERS = (
    "阿波罗",
    "apollo",
    "nasa",
    "skylab",
    "天空实验室",
    "电报",
    "备忘录",
    "汇报",
    "转录稿",
    "转录",
    "证词",
    "解密文件",
    "解密幻灯",
    "slides",
    "邮件",
    "格鲁吉亚",
    "墨西哥",
    "巴布亚",
    "塔吉克",
    "western us",
    "orbs",
    "印太",
    "太平洋时区",
    "国会",
)
DOCUMENT_CONTENT_CUES = (
    "说了什么",
    "涉及什么",
    "如何被",
    "如何看待",
    "询问的是什么",
    "发生在",
    "描述了",
    "主要涉及",
    "讨论",
    "实验",
    "科学讨论",
    "主题",
    "内容",
    "correspondence",
    "里有哪些",
    "里有什么",
    "是否讨论",
    "如何区分",
    "在语料中如何",
    "语料中如何",
)
META_CORPUS_PATTERNS = (
    "数据库",
    "知识库",
    "系统包含",
    "你能回答什么",
    "corpus",
    "收录了",
    "语料库",
    "语料类型",
)
META_CIVILIZATION_PATTERNS = (
    "外星文明",
    "外星人种族",
    "种族",
    "文明",
)
OPINION_CONTENT_MARKERS = (
    "观点语料",
    "opinion 语料",
    "opinion语料",
    " bashar ",
    "bashar 语料",
    " aliens",
    "aliens.md",
    "小灰人",
    "爬虫族",
    "reptilian",
    "reptilians",
    "pleiadian",
    "pleiadians",
    "北欧型",
    "天狼星人",
    "nommo",
    "dogon",
    "艾莎莎尼",
    "essassani",
    "雅耶奥",
    "yahyel",
    "阿努纳奇",
    "anunnaki",
    "霍普金斯维尔",
    "孟照国",
    "小绿人",
    "开放接触",
    "传讯",
    "通灵",
)
OPINION_CONTENT_CUES = (
    "在语料中",
    "语料里",
    "语料中",
    "如何介绍",
    "如何描述",
    "如何关联",
    "如何定位",
    "如何记录",
    "如何标注",
    "有什么说法",
    "特点是什么",
    "属于什么类型",
    "可信度的说明",
    "汇编里",
    "叙事中",
    "是同一概念",
    "官方还是观点",
    "有哪些说法",
    "典型特征",
    "是什么来历",
    "同一类型",
)


def _contains(text: str, patterns: tuple[str, ...]) -> bool:
    lower = text.lower()
    return any(p in lower or p in text for p in patterns)


def _is_document_content_question(query: str) -> bool:
    if re.search(r"有什么区别|有何不同|差异在哪|差异是什么", query):
        return True
    if not _contains(query, DOCUMENT_CONTENT_MARKERS):
        return False
    return _contains(query, DOCUMENT_CONTENT_CUES)


def _is_opinion_content_question(query: str) -> bool:
    if _contains(query, OPINION_CONTENT_MARKERS):
        return True
    if _contains(query, ("观点语料", "opinion")) and _contains(
        query,
        (
            "如何",
            "什么",
            "哪些",
            "特点",
            "描述",
            "定位",
            "记录",
            "说法",
            "类型",
            "标注",
            "不同",
            "证据",
        ),
    ):
        return True
    if _contains(query, OPINION_CONTENT_CUES) and (
        _contains(query, OPINION_PATTERNS) or _contains(query, OPINION_CONTENT_MARKERS)
    ):
        return True
    return False


def _is_corpus_inventory_question(query: str) -> bool:
    if "语料" not in query:
        return False
    if META_SCOPE_PREFIX.search(query):
        return True
    if _contains(
        query,
        ("有哪些", "多少", "什么类型", "包含哪些", "收录哪些", "几种", "几份"),
    ):
        return not _contains(query, FACT_CHECK_PATTERNS) and not _contains(
            query, DOCUMENT_CONTENT_MARKERS
        )
    return False


def _is_corpus_meta(query: str) -> bool:
    if _contains(query, ("图谱", "graph")):
        return False
    if _is_document_content_question(query):
        return False
    if _is_opinion_content_question(query):
        return False
    if _contains(query, META_CORPUS_PATTERNS):
        return True
    if ("哪些" in query or "包含" in query) and _contains(
        query, META_CIVILIZATION_PATTERNS
    ):
        if META_SCOPE_PREFIX.search(query) or query.startswith("你"):
            return True
        return False
    if _contains(query, META_LIST_SCOPE_PATTERNS):
        return True
    if META_SCOPE_PREFIX.search(query) and (
        "哪些" in query or "什么类型" in query or "多少" in query
    ):
        return True
    if _is_corpus_inventory_question(query):
        return True
    return False


def _is_high_confidence_corpus_meta(query: str) -> bool:
    """Fast path: system inventory questions that rarely need LLM disambiguation."""
    if _is_document_content_question(query) or _is_opinion_content_question(query):
        return False
    if any(phrase in query for phrase in HIGH_CONFIDENCE_CORPUS_PHRASES):
        return True
    if _is_corpus_meta(query) and (
        META_SCOPE_PREFIX.search(query) or query.startswith("你")
    ):
        return True
    return False


def _is_high_confidence_opinion_entity(query: str) -> str | None:
    """Fast path: clear bashar entity without comparison / official contrast."""
    entity = detect_opinion_entity(query)
    if not entity:
        return None
    if _contains(query, HYBRID_PATTERNS):
        return None
    if _contains(query, FACT_CHECK_PATTERNS) and _contains(
        query, ("官方", "解密", "declassified", "dod", "国务院", "战争部")
    ):
        return None
    return entity


def _is_photo_inventory_query(query: str) -> bool:
    """Count/list photo questions → corpus inventory, not CLIP retrieval."""
    if re.search(r"(有多少|有几|几张|多少张|一共多少|共有多少|总共多少).*(照片|图片|图像)", query):
        return True
    if re.search(r"(照片|图片|图像).*(有多少|多少张|几张|清单|目录|列表)", query):
        return True
    if re.search(r"(收录|库里|知识库|系统里).*(几|多少).*(照片|图片|图像)", query):
        return True
    return False


def _is_strong_multimodal_query(query: str) -> bool:
    if _is_photo_inventory_query(query):
        return False
    if _contains(query, HYBRID_PATTERNS) and (
        _contains(query, FACT_CHECK_PATTERNS)
        or _contains(query, OPINION_PATTERNS)
        or detect_opinion_entity(query)
    ):
        return False

    lower = query.lower()
    if re.search(r"有没有.*(照片|图片|图像)", query):
        return True
    if re.search(r"(照片|图片|图像|配图)", query) and re.search(
        r"(官方|uap|ufo|阿波罗|apollo|fbi|椭球|雪茄|199\d|20\d{2}|sts-?\d+|哥伦比亚)",
        lower + query,
        re.I,
    ):
        return True
    if re.search(r"阿波罗.*(照片|图片|图像)", query, re.I):
        return True
    if re.search(r"fbi.*(图|照片|图片)", query, re.I):
        return True
    return _contains(query, STRONG_MULTIMODAL_PATTERNS)


def _is_strong_graph_query(query: str) -> bool:
    if _contains(query, STRONG_GRAPH_PATTERNS):
        return True
    if re.search(r"哪些.*(文件|文档|解密)", query):
        return True
    if re.search(r"(关联|涉及|对应).*(文件|文档)", query):
        return True
    if re.search(r"被哪些.*提及", query):
        return True
    return False


def _try_fast_path(
    query: str,
    constraints: MultimodalConstraints | None = None,
) -> RouteDecision | None:
    # Photo count/list before multimodal — otherwise 「有多少照片」hits CLIP.
    if _is_photo_inventory_query(query) or _is_high_confidence_corpus_meta(query):
        intent: IntentType = "corpus_meta"
        return RouteDecision(
            intent_type=intent,
            reasoning="高置信语料/图片清单询问，跳过 LLM 直接读取静态目录",
            sub_tasks=decompose_tasks(query, intent, constraints),
            route_method="fast",
        )

    if _is_strong_multimodal_query(query):
        intent = "multimodal"
        return RouteDecision(
            intent_type=intent,
            reasoning="高置信图像/照片检索，跳过 LLM 直接使用 CLIP",
            sub_tasks=decompose_tasks(query, intent, constraints),
            route_method="fast",
        )

    if _is_strong_graph_query(query):
        intent = "graph_query"
        return RouteDecision(
            intent_type=intent,
            reasoning="高置信图谱关联查询，跳过 LLM 使用 FalkorDB",
            sub_tasks=decompose_tasks(query, intent, constraints),
            route_method="fast",
        )

    entity = _is_high_confidence_opinion_entity(query)
    if entity:
        intent = "opinion"
        return RouteDecision(
            intent_type=intent,
            reasoning=f"高置信观点实体「{entity}」，跳过 LLM 检索 opinion 语料",
            sub_tasks=decompose_tasks(query, intent, constraints),
            route_method="fast",
        )

    return None


def classify_intent_rules(query: str) -> tuple[IntentType, str]:
    """Keyword/heuristic router — used as fallback when LLM unavailable."""
    if _is_photo_inventory_query(query):
        return "corpus_meta", "高优先级：图片数量/清单询问"

    if _is_strong_multimodal_query(query):
        return "multimodal", "高优先级：图像/照片/UAP 配图检索"

    if _is_strong_graph_query(query):
        return "graph_query", "高优先级：文档/实体关联图谱查询"

    entity = detect_opinion_entity(query)

    if _contains(query, HYBRID_PATTERNS) and (
        _contains(query, FACT_CHECK_PATTERNS)
        or _contains(query, OPINION_PATTERNS)
        or entity
    ):
        return "hybrid", "检测到对比/差异类问题，需同时检索官方解密与观点语料"

    if entity:
        return (
            "opinion",
            f"识别到观点实体「{entity}」（含别名/错别字匹配），检索 opinion 语料",
        )

    if _is_opinion_content_question(query):
        return "opinion", "匹配观点/流派语料内容询问，检索 opinion 语料"

    if _contains(query, ("哪些文件", "同时提到")) or (
        _contains(query, GRAPH_PATTERNS)
        and _contains(query, ("哪些", "同时", "节点", "对应"))
    ):
        return "graph_query", "匹配图谱关联查询关键词，使用 FalkorDB 检索"

    if _is_corpus_meta(query):
        return "corpus_meta", "语料清单/范围询问，直接读取静态目录"

    scores: dict[IntentType, int] = {
        "fact_check": 0,
        "opinion": 0,
        "multimodal": 0,
        "graph_query": 0,
        "hybrid": 0,
    }
    if _contains(query, FACT_CHECK_PATTERNS):
        scores["fact_check"] += 2
    if _contains(query, OPINION_PATTERNS):
        scores["opinion"] += 2
    if _contains(query, MULTIMODAL_PATTERNS):
        scores["multimodal"] += 2
    if _contains(query, GRAPH_PATTERNS):
        scores["graph_query"] += 2

    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        return (
            "fact_check",
            "未匹配特定关键词，检索官方解密语料",
        )

    reasons = {
        "fact_check": "匹配官方解密/事实核查关键词",
        "opinion": "匹配巴夏/观点类关键词",
        "multimodal": "匹配图像/视频检索关键词，使用 CLIP 检索",
        "graph_query": "匹配图谱关联关键词，使用 FalkorDB 检索",
        "hybrid": "匹配混合查询关键词",
        "corpus_meta": "语料清单/范围询问",
    }
    return best, reasons[best]


def query_mentions_images(query: str) -> bool:
    return _contains(query, MULTIMODAL_PATTERNS)


def classify_intent(query: str) -> tuple[IntentType, str]:
    """Public alias — rules-based intent (tests & fallback)."""
    return classify_intent_rules(query)


def _route_with_rules(
    query: str,
    constraints: MultimodalConstraints | None = None,
) -> RouteDecision:
    intent, reasoning = classify_intent_rules(query)
    return RouteDecision(
        intent_type=intent,
        reasoning=f"规则回退: {reasoning}",
        sub_tasks=decompose_tasks(query, intent, constraints),
        route_method="rules",
    )


def route_query(
    query: str,
    *,
    user_query: str | None = None,
    chat_history: list[dict] | None = None,
    multimodal_constraints: MultimodalConstraints | None = None,
) -> RouteDecision:
    """
    Hybrid router:
    1. High-confidence fast path (corpus inventory / clear bashar entity)
    2. LLM function calling (when API key available)
    3. Rules fallback
    """
    fast = _try_fast_path(query, multimodal_constraints)
    if fast is not None:
        return fast

    if llm_routing_available():
        try:
            return route_with_llm(
                query,
                user_query=user_query,
                chat_history=chat_history,
                multimodal_constraints=multimodal_constraints,
            )
        except Exception as exc:
            logger.warning("LLM router failed, falling back to rules: %s", exc)

    return _route_with_rules(query, multimodal_constraints)


def decompose_tasks(
    query: str,
    intent_type: IntentType,
    constraints: MultimodalConstraints | None = None,
    *,
    use_graph: bool = True,
) -> list[SubTask]:
    top_k = settings.rerank_top_k
    base_params = {
        "top_k": top_k,
        "use_reranker": settings.reranker_enabled,
    }
    # Hybrid: ANN@retrieval_top_k per corpus, no per-path rerank (unified later).
    hybrid_params = {
        "top_k": settings.retrieval_top_k,
        "use_reranker": False,
    }
    tasks: list[SubTask] = []

    if intent_type == "fact_check":
        tasks.append(_task("vector_search", "declassified", query, base_params))
    elif intent_type == "opinion":
        tasks.append(_task("vector_search", "opinion", query, base_params))
    elif intent_type == "corpus_meta":
        tasks.append(_task("corpus_inventory", "all", query, {}))
    elif intent_type == "hybrid":
        tasks.extend(
            [
                _task("vector_search", "declassified", query, hybrid_params, suffix="dc"),
                _task("vector_search", "opinion", query, hybrid_params, suffix="op"),
            ]
        )
    elif intent_type == "multimodal":
        if should_run_multimodal_search(constraints):
            tasks.append(
                _task(
                    "multimodal_search",
                    "all",
                    query,
                    mm_task_params(constraints, top_k=settings.multimodal_top_k),
                )
            )
    elif intent_type == "graph_query":
        # E3 ablation: no FalkorDB — full-corpus text retrieval (official + opinion).
        if use_graph:
            tasks.append(_task("graph_query", "all", query, base_params))
        else:
            tasks.extend(
                [
                    _task("vector_search", "declassified", query, base_params, suffix="dc"),
                    _task("vector_search", "opinion", query, base_params, suffix="op"),
                ]
            )
    else:
        tasks.append(_task("vector_search", "declassified", query, base_params))

    if (
        intent_type != "multimodal"
        and _contains(query, MULTIMODAL_PATTERNS)
        and should_run_multimodal_search(constraints)
    ):
        tasks.append(
            _task(
                "multimodal_search",
                "all",
                query,
                mm_task_params(constraints, top_k=settings.multimodal_top_k),
                suffix="mm",
            )
        )
    return apply_mm_constraints_to_tasks(tasks, constraints)


def _task(
    task_type: str,
    corpus: str,
    query: str,
    params: dict,
    suffix: str = "",
) -> SubTask:
    task_id = f"t_{uuid.uuid4().hex[:8]}"
    if suffix:
        task_id = f"{task_id}_{suffix}"
    return SubTask(
        task_id=task_id,
        task_type=task_type,  # type: ignore[arg-type]
        corpus=corpus,  # type: ignore[arg-type]
        query=query,
        params=params,
    )


def router_node(state: AgentState) -> AgentState:
    start = time.perf_counter()
    query = state.get("retrieval_query") or state["user_query"]
    use_graph = state.get("use_graph", True)
    mm_raw = state.get("multimodal_constraints")
    constraints = (
        MultimodalConstraints.from_dict(mm_raw)
        if isinstance(mm_raw, dict)
        else None
    )
    decision = route_query(
        query,
        user_query=state.get("user_query"),
        chat_history=state.get("chat_history"),
        multimodal_constraints=constraints,
    )
    sub_tasks = decision.sub_tasks
    # E3: keep graph_query intent, but never emit FalkorDB tasks.
    if not use_graph:
        if decision.intent_type == "graph_query" or any(
            t.get("task_type") == "graph_query" for t in sub_tasks
        ):
            sub_tasks = decompose_tasks(
                query,
                "graph_query",
                constraints,
                use_graph=False,
            )
    else:
        # Temporal before/after questions need FalkorDB Event year filtering.
        temporal = parse_temporal_constraint(query)
        if temporal is not None and not any(
            t.get("task_type") == "graph_query" for t in sub_tasks
        ):
            top_k = settings.rerank_top_k
            sub_tasks = list(sub_tasks) + [
                _task(
                    "graph_query",
                    "all",
                    query,
                    {"top_k": top_k, "use_reranker": settings.reranker_enabled},
                    suffix="temporal",
                )
            ]
    duration_ms = (time.perf_counter() - start) * 1000

    step: TrajectoryStep = {
        "agent": "Router/Planner",
        "input_summary": state["user_query"][:120],
        "output_summary": (
            f"intent={decision.intent_type}, tasks={len(sub_tasks)}, "
            f"via={decision.route_method}, use_graph={use_graph}"
        ),
        "duration_ms": round(duration_ms, 2),
        "details": {
            "intent_type": decision.intent_type,
            "reasoning": decision.reasoning,
            "route_method": decision.route_method,
            "tool_names": decision.tool_names,
            "use_graph": use_graph,
            "sub_tasks": sub_tasks,
        },
    }
    trajectory = list(state.get("trajectory", []))
    trajectory.append(step)

    return {
        **state,
        "intent_type": decision.intent_type,
        "sub_tasks": sub_tasks,
        "router_reasoning": decision.reasoning,
        "trajectory": trajectory,
    }
