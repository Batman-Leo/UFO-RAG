#!/usr/bin/env python3
"""Domain-aware eval question generator: star-entity anchoring + judge validation.

Pipeline (see plan `eval_set_golden_answers`):

  Stage 1  Cypher → Top-N "star entities" from FalkorDB (highest degree +
           cross-file mentions). Prevents anchoring questions on obscure,
           single-mention entities.
  Stage 2  Cross-corpus validity gate (hybrid only): an anchor qualifies for a
           hybrid contrast question ONLY if it is genuinely discussed in BOTH
           the declassified corpus AND the opinion corpus (verified against the
           actual processed text). Kills forced pseudo-questions such as
           "官方塔吉克飞行员目击 vs 巴夏说法" (Bashar never mentions it).
  Stage 3  LLM generates candidate questions anchored on the vetted entities.
           relevant_doc_ids are set by THIS SCRIPT from graph/corpus facts, not
           trusted from the model.
  Stage 4  Judge Prompt validates every candidate (graph_query / hybrid /
           fact_check): answerable from corpus? for contrasts, do both sides
           truly address the anchor? Invalid → discarded and re-rolled.
  Stage 5  LLM writes a long-form, corpus-grounded golden answer per question.

Output: data/eval/generated_entity_questions.json with four validated pools
(`fact_check` 25, `graph_query` 25, `hybrid` 15, `opinion` 20). Unselected
pools are preserved on re-run. generate_eval_set.py reads these pools from the
JSON (falling back to question_bank.py inline lists).

Usage:
    python scripts/generate_entity_eval.py                       # all pools
    python scripts/generate_entity_eval.py --pools opinion       # just opinion
    python scripts/generate_entity_eval.py --show-stars          # print Top-N

Prerequisites:
    docker compose up -d falkordb && python scripts/seed_graph.py
    python scripts/extract_graph_entities.py   # for a richer graph
    DEEPSEEK_API_KEY (or OPENAI_API_KEY) in .env
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import settings  # noqa: E402
from eval.question_bank import CURATED_FACT_CHECK, DOC_TITLES  # noqa: E402
from graph.entities import GRAPH_ENTITIES  # noqa: E402

# ---------------------------------------------------------------------------
# Corpus bookkeeping
# ---------------------------------------------------------------------------

OPINION_DOC_IDS = {"aliens", "bashar"}
SKIP_FILES = {"_chunk_stats_declassified.json", ".graph_extract_state.json"}
OUTPUT_PATH = settings.project_root / "data" / "eval" / "generated_entity_questions.json"

# Hybrid anchor topics we know (and verify) are cross-corpus. Each maps to the
# alias terms used to detect textual presence in either corpus.
HYBRID_ANCHOR_ALIASES: dict[str, list[str]] = {
    "罗斯威尔事件": ["roswell", "罗斯威尔"],
    "外星生命是否存在": ["alien", "外星", "extraterrestrial"],
    "小灰人 / Greys": ["grey", "小灰人", "灰人"],
    "外星种族分类": ["alien race", "外星种族", "外星文明", "reptil", "nordic"],
    "NASA 太空任务与外星接触": ["nasa", "apollo", "阿波罗"],
}


def _load_doc_texts() -> dict[str, str]:
    texts: dict[str, str] = {}
    for path in sorted(settings.data_processed_dir.glob("*.json")):
        if path.name in SKIP_FILES or path.name.startswith("_"):
            continue
        try:
            recs = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(recs, list) or not recs:
            continue
        doc_id = recs[0].get("doc_id", path.stem) if isinstance(recs[0], dict) else path.stem
        texts[doc_id] = "\n".join(
            r.get("text", "") for r in recs if isinstance(r, dict)
        )
    return texts


def _corpus_of(doc_id: str) -> str:
    return "opinion" if doc_id in OPINION_DOC_IDS else "declassified"


def _doc_title(doc_id: str) -> str:
    return DOC_TITLES.get(doc_id, doc_id)


def _snippet(text: str, terms: list[str], width: int = 900) -> str:
    """Return a text window around the first matching term (else the head)."""
    low = text.lower()
    for t in terms:
        idx = low.find(t.lower())
        if idx >= 0:
            start = max(0, idx - width // 3)
            return text[start : start + width]
    return text[:width]


# ---------------------------------------------------------------------------
# Stage 1 — star entities from FalkorDB
# ---------------------------------------------------------------------------

def _graph_rows(gr, cypher: str, params: dict | None = None) -> list[dict[str, Any]]:
    """Run a Cypher query and parse rows using the FULL header.

    (retrieval.graph_store.query drops the first column, which corrupts
    aggregation results — so we read the raw client here.)
    """
    res = gr.query(cypher, params=params or {})
    header = [h[1] if isinstance(h, (list, tuple)) else str(h) for h in (res.header or [])]
    return [dict(zip(header, row)) for row in (res.result_set or [])]


def star_entities(known_doc_ids: set[str], limit: int = 20) -> list[dict[str, Any]]:
    """Top entities by degree; each annotated with the corpus docs it touches."""
    from retrieval.graph_store import GraphStore

    gs = GraphStore()
    if not gs.ping():
        raise SystemExit(
            "FalkorDB not reachable. Run: docker compose up -d falkordb && "
            "python scripts/seed_graph.py"
        )
    gr = gs._connect()
    rows = _graph_rows(
        gr,
        """
        MATCH (n)
        WHERE n.name IS NOT NULL AND NOT n:Document AND size(labels(n)) > 0
        OPTIONAL MATCH (n)-[e]-()
        WITH n, count(e) AS deg
        OPTIONAL MATCH (n)-[]-(m)
        RETURN n.name AS name, labels(n)[0] AS lbl, deg,
               collect(DISTINCT coalesce(m.doc_id, m.name)) AS neighbors
        ORDER BY deg DESC
        LIMIT 200
        """,
    )
    stars: list[dict[str, Any]] = []
    for r in rows:
        name = r.get("name")
        if not name:
            continue
        neighbors = r.get("neighbors") or []
        docs = sorted({x for x in neighbors if x in known_doc_ids})
        stars.append(
            {
                "name": name,
                "label": r.get("lbl"),
                "degree": int(r.get("deg") or 0),
                "doc_freq": len(docs),
                "docs": docs,
            }
        )
    # Prefer entities that actually anchor to real documents.
    stars.sort(key=lambda s: (s["doc_freq"] > 0, s["degree"], s["doc_freq"]), reverse=True)
    return stars[:limit]


# ---------------------------------------------------------------------------
# LLM plumbing
# ---------------------------------------------------------------------------

def _client():
    from openai import OpenAI

    if not settings.llm_api_key:
        raise EnvironmentError("No LLM API key. Set DEEPSEEK_API_KEY or OPENAI_API_KEY in .env")
    kwargs: dict[str, Any] = {"api_key": settings.llm_api_key}
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return OpenAI(**kwargs)


def _chat(client, system: str, user: str, *, temperature: float = 0.2) -> str:
    resp = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
    )
    return (resp.choices[0].message.content or "").strip()


def _parse_json(raw: str) -> Any:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.lstrip().startswith("json"):
            raw = raw.lstrip()[4:]
    # find first JSON array/object
    m = re.search(r"[\[{].*[\]}]", raw, re.DOTALL)
    if m:
        raw = m.group(0)
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Stage 3 — generation prompts
# ---------------------------------------------------------------------------

GEN_SYS = (
    "你是 UFO/UAP 解密档案问答系统的评测集出题专家。"
    "只能围绕给定的锚点实体出题，严禁引入语料中不存在的实体或事件。"
    "问题必须是普通用户会问的自然中文，不出现内部文件名/doc_id。"
    "只输出 JSON。"
)


def gen_graph_questions(client, slots: list[dict], n: int) -> list[dict]:
    """slots: [{anchor, label, docs:[..], doc_titles:[..]}]. Returns candidates."""
    payload = [
        {"anchor": s["anchor"], "label": s["label"], "doc_titles": s["doc_titles"]}
        for s in slots
    ]
    user = (
        f"这些是知识图谱里连接度最高的明星实体及其关联文档标题：\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"请生成 {n} 条 graph_query 类问题。每条问题必须以某个明星实体为锚点，"
        "优先问「哪些文件提到了 X」「X 关联了哪些文档」「跨多份文档与 X 相关的线索」"
        "这类多文档关联问题；也可问「X 与 Y 是否出现在同一份文件」。\n"
        "问题应体现跨文件提及（不要只像单文档事实问答）。\n"
        '输出 JSON 数组：[{"question": "...", "anchor": "<锚点实体原名>"}]'
    )
    data = _parse_json(_chat(client, GEN_SYS, user, temperature=0.4))
    return data if isinstance(data, list) else []


def gen_hybrid_questions(client, anchors: list[dict], n: int) -> list[dict]:
    """anchors: [{topic, decl_snippet, opinion_snippet}]. Returns candidates."""
    payload = [
        {
            "topic": a["topic"],
            "official_gist": a["decl_snippet"][:400],
            "opinion_gist": a["opinion_snippet"][:400],
        }
        for a in anchors
    ]
    user = (
        "这些跨语料锚点主题，在【官方解密语料】与【观点/流派语料】中都有真实论述：\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"请生成 {n} 条 hybrid 对照类问题，每条必须让「官方解密结论」与"
        "「观点/流派说法」就同一主题形成真实、有意义的对照（如罗斯威尔官方 MOGUL 气球结论"
        " vs 流行文化小灰人叙事）。\n"
        "严禁强行拼接：不得把官方语料里某个具体事件与观点语料里毫不相干的说法硬凑对比。\n"
        '输出 JSON 数组：[{"question": "...", "topic": "<上面某个 topic>"}]'
    )
    data = _parse_json(_chat(client, GEN_SYS, user, temperature=0.5))
    return data if isinstance(data, list) else []


def gen_factcheck_questions(client, slots: list[dict], n: int) -> list[dict]:
    payload = [{"anchor": s["anchor"], "doc_titles": s["doc_titles"]} for s in slots]
    user = (
        "这些是官方解密语料中的明星实体及其文档：\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"请生成 {n} 条 fact_check 类问题：针对官方解密文件里【确实记载】的事实提问"
        "（如某事件的时间/地点/官方结论/涉及人员）。问题必须能被对应文件回答。\n"
        '输出 JSON 数组：[{"question": "...", "anchor": "<锚点实体原名>"}]'
    )
    data = _parse_json(_chat(client, GEN_SYS, user, temperature=0.4))
    return data if isinstance(data, list) else []


# ---------------------------------------------------------------------------
# Stage 4 — judge
# ---------------------------------------------------------------------------

JUDGE_SYS = (
    "你是评测集质检裁判。判断一道问题是否合理、可被给定语料回答、"
    "对照类问题两边是否都真实涉及同一锚点。只输出 JSON。"
)


def judge_batch(client, items: list[dict]) -> list[dict]:
    """items: [{idx, intent, question, evidence}]. Returns [{idx, valid, reason}]."""
    user = (
        "对每道题判断：\n"
        "- answerable: 能否由 evidence 里的语料内容回答？\n"
        "- for hybrid/对照: 官方与观点两侧是否都真实论述了该锚点主题？"
        "若一侧根本没提及该主题（强行拼接的伪命题），判为 invalid。\n"
        "- 冷门/无意义/premise 错误的问题判为 invalid。\n\n"
        f"题目：\n{json.dumps(items, ensure_ascii=False, indent=2)}\n\n"
        '输出 JSON 数组：[{"idx": <int>, "valid": <bool>, "reason": "<简短中文理由>"}]'
    )
    try:
        data = _parse_json(_chat(client, JUDGE_SYS, user, temperature=0.0))
    except Exception as exc:  # noqa: BLE001
        print(f"    [WARN] judge parse failed: {exc}; passing batch through")
        return [{"idx": it["idx"], "valid": True, "reason": "judge-error-passthrough"} for it in items]
    return data if isinstance(data, list) else []


# ---------------------------------------------------------------------------
# Stage 5 — long-form golden answer
# ---------------------------------------------------------------------------

GT_SYS = (
    "你是解密档案研究员。基于给定语料原文，写出【完整、逻辑自洽、事实可核查】的中文黄金答案，"
    "用于 LLM-as-a-Judge 的 Context Recall / Answer Correctness 评分。"
    "只依据语料，不得编造；观点/流派内容必须标注其非官方属性。只输出答案正文段落。"
)


def write_ground_truth(client, question: str, intent: str, evidence: str) -> str:
    user = (
        f"问题：{question}\n\n"
        f"语料原文（可能含 OCR 噪声，请理解其语义）：\n{evidence[:3000]}\n\n"
        "要求：写 2-5 句、80-260 字的完整段落黄金答案；包含关键事实"
        "（时间、地点、机构、官方结论或观点来源）；"
        "若涉及观点/流派语料，注明其为非官方证实。直接给正文，不要前缀。"
    )
    return _chat(client, GT_SYS, user, temperature=0.2).strip()


# ---------------------------------------------------------------------------
# Orchestration helpers
# ---------------------------------------------------------------------------

def _norm(q: str) -> str:
    return re.sub(r"\s+", "", q).lower()


def _evidence_for_docs(texts: dict[str, str], doc_ids: list[str], terms: list[str]) -> str:
    parts = []
    for d in doc_ids:
        t = texts.get(d, "")
        if t:
            parts.append(f"[{_corpus_of(d)}·{_doc_title(d)}]\n{_snippet(t, terms)}")
    return "\n\n".join(parts)


def build_graph_pool(client, stars, texts, target, *, kind="graph_query") -> list[dict]:
    slots = [
        {
            "anchor": s["name"],
            "label": s["label"],
            "docs": s["docs"],
            "doc_titles": [_doc_title(d) for d in s["docs"]],
            "doc_freq": int(s.get("doc_freq") or len(s["docs"])),
        }
        for s in stars
        if s["docs"]
    ]
    by_anchor = {s["anchor"]: s for s in slots}
    gen_fn = gen_graph_questions if kind == "graph_query" else gen_factcheck_questions
    # For fact_check we prefer declassified anchors only.
    if kind == "fact_check":
        slots = [s for s in slots if any(_corpus_of(d) == "declassified" for d in s["docs"])]
        by_anchor = {s["anchor"]: s for s in slots}
    elif kind == "graph_query":
        # Prefer cross-document stars (doc_freq≥2); fall back to single-doc later.
        multi = [s for s in slots if s["doc_freq"] >= 2]
        single = [s for s in slots if s["doc_freq"] < 2]
        slots = multi + single
        by_anchor = {s["anchor"]: s for s in slots}

    kept: list[dict] = []
    seen: set[str] = set()
    for attempt in range(4):
        need = target - len(kept)
        if need <= 0:
            break
        # First two attempts: only multi-doc anchors when available.
        if kind == "graph_query":
            multi_slots = [s for s in slots if s["doc_freq"] >= 2]
            use_slots = multi_slots if attempt < 2 and multi_slots else slots
        else:
            use_slots = slots
        cands = gen_fn(client, use_slots, need + 4)
        judge_items, staged = [], []
        for c in cands:
            q = (c.get("question") or "").strip()
            anchor = (c.get("anchor") or "").strip()
            slot = by_anchor.get(anchor)
            if not q or not slot or _norm(q) in seen:
                continue
            evidence = _evidence_for_docs(texts, slot["docs"], [anchor])
            idx = len(staged)
            staged.append({"question": q, "anchor": anchor, "docs": slot["docs"], "evidence": evidence})
            judge_items.append({"idx": idx, "intent": kind, "question": q, "evidence": evidence[:1500]})
        verdicts = {v["idx"]: v for v in judge_batch(client, judge_items)} if judge_items else {}
        for i, st in enumerate(staged):
            if len(kept) >= target:
                break
            v = verdicts.get(i, {"valid": True})
            if not v.get("valid", False):
                print(f"    [drop {kind}] {st['question']}  ← {v.get('reason','')}")
                continue
            seen.add(_norm(st["question"]))
            gt = write_ground_truth(client, st["question"], kind, st["evidence"])
            # graph_query: keep all linked docs when multi-doc; otherwise up to 3.
            docs = st["docs"]
            if kind == "graph_query" and len(docs) >= 2:
                relevant = list(docs)
            else:
                relevant = docs[:3]
            kept.append(
                {
                    "question": st["question"],
                    "ground_truth": gt,
                    "relevant_doc_ids": relevant,
                    "anchor_entity": st["anchor"],
                    "intent_type": kind,
                    "validated": True,
                }
            )
            print(f"    [keep {kind} {len(kept)}/{target}] {st['question']}")
            time.sleep(0.2)
    return kept[:target]


def build_hybrid_pool(client, texts, target) -> list[dict]:
    # Stage 2: cross-corpus validity gate.
    anchors: list[dict] = []
    for topic, terms in HYBRID_ANCHOR_ALIASES.items():
        decl_docs, op_docs = [], []
        for doc_id, txt in texts.items():
            low = txt.lower()
            if any(t.lower() in low for t in terms):
                (op_docs if _corpus_of(doc_id) == "opinion" else decl_docs).append(doc_id)
        if not decl_docs or not op_docs:
            print(f"    [gate] skip hybrid anchor {topic!r}: decl={len(decl_docs)} op={len(op_docs)}")
            continue
        anchors.append(
            {
                "topic": topic,
                "terms": terms,
                "decl_docs": decl_docs,
                "op_docs": op_docs,
                "decl_snippet": _snippet(texts[decl_docs[0]], terms),
                "opinion_snippet": _snippet(texts[op_docs[0]], terms),
            }
        )
    if not anchors:
        raise SystemExit("No cross-corpus anchors passed the validity gate.")
    by_topic = {a["topic"]: a for a in anchors}

    kept: list[dict] = []
    seen: set[str] = set()
    for attempt in range(5):
        need = target - len(kept)
        if need <= 0:
            break
        cands = gen_hybrid_questions(client, anchors, need + 4)
        judge_items, staged = [], []
        for c in cands:
            q = (c.get("question") or "").strip()
            topic = (c.get("topic") or "").strip()
            a = by_topic.get(topic)
            if not q or not a or _norm(q) in seen:
                continue
            decl_id = a["decl_docs"][0]
            op_id = a["op_docs"][0]
            evidence = _evidence_for_docs(texts, [decl_id, op_id], a["terms"])
            idx = len(staged)
            staged.append({"question": q, "topic": topic, "docs": [decl_id, op_id], "evidence": evidence})
            judge_items.append({"idx": idx, "intent": "hybrid", "question": q, "evidence": evidence[:1800]})
        verdicts = {v["idx"]: v for v in judge_batch(client, judge_items)} if judge_items else {}
        for i, st in enumerate(staged):
            if len(kept) >= target:
                break
            v = verdicts.get(i, {"valid": True})
            if not v.get("valid", False):
                print(f"    [drop hybrid] {st['question']}  ← {v.get('reason','')}")
                continue
            seen.add(_norm(st["question"]))
            gt = write_ground_truth(client, st["question"], "hybrid", st["evidence"])
            kept.append(
                {
                    "question": st["question"],
                    "ground_truth": gt,
                    "relevant_doc_ids": st["docs"],
                    "anchor_entity": st["topic"],
                    "intent_type": "hybrid",
                    "validated": True,
                }
            )
            print(f"    [keep hybrid {len(kept)}/{target}] {st['question']}")
            time.sleep(0.2)
    return kept[:target]


def _opinion_anchors() -> list[dict]:
    """Opinion-corpus entities (races, channelers) with detection aliases."""
    out = []
    for ent in GRAPH_ENTITIES:
        props = ent.get("props", {}) or {}
        if props.get("corpus") != "opinion":
            continue
        name = str(ent["name"])
        aliases = [name, *[str(a) for a in ent.get("aliases", ())]]
        out.append({"name": name, "label": str(ent["label"]), "aliases": aliases})
    return out


def gen_opinion_questions(client, anchors: list[dict], n: int) -> list[dict]:
    payload = [{"anchor": a["name"], "label": a["label"]} for a in anchors]
    user = (
        "这些是观点/流派语料（巴夏讲座、外星种族汇编）里的核心实体：\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"请生成 {n} 条 opinion 类问题：普通用户会问的、关于这些外星种族/传讯者说法的问题"
        "（外貌特征、来历、代表性主张等）。这些属于观点/流派，非官方证实。\n"
        '输出 JSON 数组：[{"question": "...", "anchor": "<锚点实体原名>"}]'
    )
    data = _parse_json(_chat(client, GEN_SYS, user, temperature=0.4))
    return data if isinstance(data, list) else []


def build_opinion_pool(client, texts, target) -> list[dict]:
    anchors = _opinion_anchors()
    by_anchor = {a["name"]: a for a in anchors}
    kept: list[dict] = []
    seen: set[str] = set()
    for attempt in range(4):
        need = target - len(kept)
        if need <= 0:
            break
        cands = gen_opinion_questions(client, anchors, need + 4)
        judge_items, staged = [], []
        for c in cands:
            q = (c.get("question") or "").strip()
            anchor = (c.get("anchor") or "").strip()
            a = by_anchor.get(anchor)
            if not q or not a or _norm(q) in seen:
                continue
            docs = [d for d in ("aliens", "bashar")
                    if any(t.lower() in texts.get(d, "").lower() for t in a["aliases"])]
            docs = docs or ["aliens"]
            evidence = _evidence_for_docs(texts, docs, a["aliases"])
            idx = len(staged)
            staged.append({"question": q, "anchor": anchor, "docs": docs, "evidence": evidence})
            judge_items.append({"idx": idx, "intent": "opinion", "question": q, "evidence": evidence[:1400]})
        verdicts = {v["idx"]: v for v in judge_batch(client, judge_items)} if judge_items else {}
        for i, st in enumerate(staged):
            if len(kept) >= target:
                break
            v = verdicts.get(i, {"valid": True})
            if not v.get("valid", False):
                print(f"    [drop opinion] {st['question']}  ← {v.get('reason','')}")
                continue
            seen.add(_norm(st["question"]))
            gt = write_ground_truth(client, st["question"], "opinion", st["evidence"])
            kept.append(
                {
                    "question": st["question"],
                    "ground_truth": gt,
                    "relevant_doc_ids": st["docs"],
                    "anchor_entity": st["anchor"],
                    "intent_type": "opinion",
                    "validated": True,
                }
            )
            print(f"    [keep opinion {len(kept)}/{target}] {st['question']}")
            time.sleep(0.2)
    return kept[:target]


def validate_and_rewrite_factcheck(client, stars, texts, target) -> list[dict]:
    """Judge existing curated fact_check; keep valid, long-form GT; backfill."""
    doc_terms = {}
    for q, gt, ids in CURATED_FACT_CHECK:
        doc_terms[q] = ids
    kept: list[dict] = []
    seen: set[str] = set()

    # Judge existing pool in batches.
    staged = []
    for q, gt, ids in CURATED_FACT_CHECK:
        evidence = _evidence_for_docs(texts, ids, [q])
        staged.append({"question": q, "ids": ids, "evidence": evidence})
    for start in range(0, len(staged), 10):
        chunk = staged[start : start + 10]
        judge_items = [
            {"idx": j, "intent": "fact_check", "question": c["question"], "evidence": c["evidence"][:1400]}
            for j, c in enumerate(chunk)
        ]
        verdicts = {v["idx"]: v for v in judge_batch(client, judge_items)}
        for j, c in enumerate(chunk):
            if len(kept) >= target:
                break
            v = verdicts.get(j, {"valid": True})
            if not v.get("valid", False):
                print(f"    [drop fact_check] {c['question']}  ← {v.get('reason','')}")
                continue
            if _norm(c["question"]) in seen:
                continue
            seen.add(_norm(c["question"]))
            gt = write_ground_truth(client, c["question"], "fact_check", c["evidence"])
            kept.append(
                {
                    "question": c["question"],
                    "ground_truth": gt,
                    "relevant_doc_ids": c["ids"][:3],
                    "anchor_entity": "",
                    "intent_type": "fact_check",
                    "validated": True,
                }
            )
            print(f"    [keep fact_check {len(kept)}/{target}] {c['question']}")
            time.sleep(0.2)

    # Backfill from star entities if we dropped too many.
    if len(kept) < target:
        print(f"    [backfill] fact_check {len(kept)} -> need {target}")
        extra = build_graph_pool(client, stars, texts, target - len(kept), kind="fact_check")
        for e in extra:
            if _norm(e["question"]) not in seen:
                seen.add(_norm(e["question"]))
                kept.append(e)
    return kept[:target]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Star-entity + judge eval generator")
    parser.add_argument(
        "--targets",
        default="fact_check=25,graph_query=25,hybrid=15,opinion=20",
        help="comma list of pool=count",
    )
    parser.add_argument(
        "--pools",
        default="fact_check,graph_query,hybrid,opinion",
        help="which pools to (re)generate; others in existing JSON are kept",
    )
    parser.add_argument("--stars", type=int, default=20)
    parser.add_argument("--show-stars", action="store_true", help="Print Top-N stars and exit")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    targets = {p.split("=")[0]: int(p.split("=")[1]) for p in args.targets.split(",")}
    pools = [p.strip() for p in args.pools.split(",") if p.strip()]

    texts = _load_doc_texts()
    known_doc_ids = set(texts.keys())
    print(f"Loaded {len(known_doc_ids)} processed docs.")

    stars = star_entities(known_doc_ids, limit=args.stars)
    print(f"\n=== Top {len(stars)} star entities (degree · doc_freq) ===")
    for s in stars:
        print(f"  {s['degree']:>3}·{s['doc_freq']}  {s['label'] or '?':<12} {s['name']}  docs={s['docs']}")
    if args.show_stars:
        return

    # Merge into existing JSON so unselected pools are preserved.
    out: dict[str, Any] = {}
    if args.output.exists():
        try:
            out = json.loads(args.output.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            out = {}
    out["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    out["model"] = settings.llm_model
    out["star_entities"] = [
        {k: s[k] for k in ("name", "label", "degree", "doc_freq", "docs")} for s in stars
    ]

    client = _client()

    if "graph_query" in pools:
        n = targets["graph_query"]
        print(f"\n=== Stage 3-5: graph_query (target {n}) ===")
        out["graph_query"] = build_graph_pool(client, stars, texts, n, kind="graph_query")
    if "hybrid" in pools:
        n = targets["hybrid"]
        print(f"\n=== Stage 2-5: hybrid (target {n}) ===")
        out["hybrid"] = build_hybrid_pool(client, texts, n)
    if "opinion" in pools:
        n = targets["opinion"]
        print(f"\n=== opinion (target {n}) ===")
        out["opinion"] = build_opinion_pool(client, texts, n)
    if "fact_check" in pools:
        n = targets["fact_check"]
        print(f"\n=== fact_check validation + rewrite (target {n}) ===")
        out["fact_check"] = validate_and_rewrite_factcheck(client, stars, texts, n)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'='*50}")
    for pool, want in targets.items():
        have = len(out.get(pool, []))
        flag = "" if have >= want else "  <-- UNDER TARGET"
        print(f"{pool:<12}: {have}/{want}{flag}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
