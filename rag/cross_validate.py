from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from graph.entities import resolve_entities_in_query
from rag.citations import ConfidenceLevel, confidence_for_hit


@dataclass
class CorpusClaims:
    corpus: str
    citation_indices: list[int]
    entities: list[str]
    excerpt_samples: list[str]


@dataclass
class CrossValidationResult:
    notes: list[str] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    has_conflict: bool = False
    summary_line: str = ""


def _extract_entities_from_text(text: str) -> list[str]:
    return [e["name"] for e in resolve_entities_in_query(text)]


def _group_hits_by_corpus(hits: list[dict[str, Any]]) -> dict[str, list[tuple[int, dict]]]:
    groups: dict[str, list[tuple[int, dict]]] = {}
    for idx, hit in enumerate(hits, start=1):
        corpus = hit.get("corpus") or "unknown"
        groups.setdefault(corpus, []).append((idx, hit))
    return groups


def extract_claims(hits: list[dict[str, Any]]) -> list[CorpusClaims]:
    """按 corpus 分组并提取实体/摘要主张（P4 MVP，规则式）。"""
    groups = _group_hits_by_corpus(hits)
    claims: list[CorpusClaims] = []
    for corpus, items in groups.items():
        indices = [i for i, _ in items]
        entities: list[str] = []
        seen: set[str] = set()
        samples: list[str] = []
        for _, hit in items:
            text = hit.get("text", "")
            if text and len(samples) < 2:
                samples.append(text[:280])
            for ent in _extract_entities_from_text(text):
                if ent not in seen:
                    seen.add(ent)
                    entities.append(ent)
        claims.append(
            CorpusClaims(
                corpus=corpus,
                citation_indices=indices,
                entities=entities,
                excerpt_samples=samples,
            )
        )
    return claims


def _count_confidence(hits: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"高可信度": 0, "中可信度": 0, "观点/流派": 0, "未验证": 0}
    for hit in hits:
        level = confidence_for_hit(hit)
        counts[level.value] = counts.get(level.value, 0) + 1
    return counts


def cross_validate(
    hits: list[dict[str, Any]],
    *,
    intent_type: str | None = None,
    query: str = "",
) -> CrossValidationResult:
    """
    多 corpus 主张比对（P4）。
    - 一致 / 多源提及 → 多源印证
    - 官方无印证 → 来源冲突（观点单方）
    - hybrid → 信源层级冲突提示
    """
    result = CrossValidationResult()
    if not hits:
        result.notes.append("未检索到可交叉验证的语料片段。")
        return result

    result.stats = _count_confidence(hits)
    claims = extract_claims(hits)
    by_corpus = {c.corpus: c for c in claims}

    query_entities = [e["name"] for e in resolve_entities_in_query(query)]
    all_entities: set[str] = set()
    for c in claims:
        all_entities.update(c.entities)
    for e in query_entities:
        all_entities.add(e)

    declassified = by_corpus.get("declassified")
    opinion = by_corpus.get("opinion")

    # --- 单方 / 多源覆盖 ---
    corpora_present = {c.corpus for c in claims if c.corpus not in ("unknown", "graph")}
    if len(corpora_present) == 1:
        only = next(iter(corpora_present))
        if only == "opinion":
            result.notes.append("单方陈述：仅命中观点/流派语料，无官方解密来源印证。")
        elif only == "declassified":
            result.notes.append("单方陈述：仅命中官方解密语料。")
        else:
            result.notes.append(f"单方陈述：语料来源为 {only}。")
    elif "declassified" in corpora_present and "opinion" in corpora_present:
        result.notes.append(
            "多源检索：同时命中官方解密与观点语料，以下需按信源层级分别理解。"
        )

    # --- 多源共同实体 ---
    if declassified and opinion:
        shared = set(declassified.entities) & set(opinion.entities)
        if shared:
            ents = "、".join(sorted(shared))
            result.notes.append(f"多源印证（话题重叠）：双方语料均提及「{ents}」。")
            result.notes.append(
                "注意：话题重叠不等于事实一致；观点层叙述不可视为官方证实。"
            )

        opinion_only = set(opinion.entities) - set(declassified.entities)
        if opinion_only and query_entities:
            overlap_q = opinion_only & set(query_entities)
            if overlap_q:
                ents = "、".join(sorted(overlap_q))
                result.conflicts.append(
                    {
                        "type": "unverified_in_declassified",
                        "topic": ents,
                        "opinion_refs": opinion.citation_indices,
                        "declassified_refs": declassified.citation_indices,
                        "message": (
                            f"来源冲突：观点语料提及「{ents}」，"
                            f"但官方解密检索片段中未出现对应记载 "
                            f"（观点 [{_fmt_refs(opinion.citation_indices)}] "
                            f"vs 官方 [{_fmt_refs(declassified.citation_indices)}]）。"
                        ),
                    }
                )
                result.has_conflict = True

    # --- hybrid 意图：强制信源层级冲突提示 ---
    if intent_type == "hybrid" and declassified and opinion:
        result.conflicts.append(
            {
                "type": "epistemic_tier",
                "message": (
                    "信源层级差异：来源 "
                    f"[{_fmt_refs(declassified.citation_indices)}] 为官方解密（高可信度），"
                    f"来源 [{_fmt_refs(opinion.citation_indices)}] 为观点/流派；"
                    "二者不可混为一谈，冲突时以官方记录为准核查事实。"
                ),
                "opinion_refs": opinion.citation_indices,
                "declassified_refs": declassified.citation_indices,
            }
        )
        if not result.has_conflict:
            result.has_conflict = True

    # --- 涂黑区域 ---
    redacted_refs = [
        i for i, h in enumerate(hits, start=1) if h.get("has_redactions")
    ]
    if redacted_refs:
        result.notes.append(
            f"含涂黑/删节内容：来源 [{_fmt_refs(redacted_refs)}]，解读时需注意信息不完整。"
        )

    # --- 多模态 / 图谱 ---
    if by_corpus.get("multimodal"):
        result.notes.append(
            "含多模态图片检索结果：可信度继承自来源文档，图片本身不构成官方证实。"
        )
    if by_corpus.get("graph"):
        result.notes.append(
            "含知识图谱检索路径：图谱关联不等于事实确认，需回到原始文档核查。"
        )

    # 汇总冲突信息到 notes
    for conflict in result.conflicts:
        result.notes.append(conflict["message"])

    # 可信度统计摘要
    n_high = result.stats.get("高可信度", 0)
    n_opinion = result.stats.get("观点/流派", 0)
    n_unverified = result.stats.get("未验证", 0)
    result.summary_line = (
        f"本回答包含 {n_high} 条高可信度来源、{n_opinion} 条观点/流派来源"
        + (f"、{n_unverified} 条未验证来源" if n_unverified else "")
        + "。"
    )
    if result.has_conflict:
        conflict_refs: list[str] = []
        for c in result.conflicts:
            conflict_refs.extend(
                [str(r) for r in c.get("opinion_refs", [])]
                + [str(r) for r in c.get("declassified_refs", [])]
            )
        unique_refs = sorted({int(r) for r in conflict_refs if str(r).isdigit()})
        if unique_refs:
            result.summary_line += (
                f" ⚠️ 注意：来源 [{_fmt_refs(unique_refs)}] 存在信源层级或印证差异，"
                "详见交叉验证备注。"
            )

    return result


def _fmt_refs(indices: list[int]) -> str:
    return ",".join(str(i) for i in sorted(set(indices)))


def format_cross_validation_block(result: CrossValidationResult) -> str:
    """生成 PROJECT_PLAN 交叉验证备注 Markdown 块。"""
    lines = ["## 交叉验证备注", ""]
    for note in result.notes:
        lines.append(f"- {note}")
    lines.extend(["", "## 可信度说明", "", result.summary_line])
    return "\n".join(lines)
