from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_NEGATION_RE = re.compile(
    r"(?:不要|别|无需|不用|不需|不希望|排除|去掉|"
    r"不(?:要|用|需|想|展示|显示|看|给|放|出))"
)

_APOLLO_12_TERMS = ("apollo 12", "apollo12", "阿波罗12", "阿波罗 12")
_APOLLO_17_TERMS = ("apollo 17", "apollo17", "阿波罗17", "阿波罗 17")
_APOLLO_GENERIC_TERMS = ("apollo", "阿波罗", "阿波罗时期", "阿波罗时代")

_IMAGE_TERMS = ("图片", "照片", "图像", "影像", "图", "摄影", "picture", "photo", "image")

_SUPPRESS_ALL_PATTERNS = (
    re.compile(r"不要(?:展示|显示|看|给|放|出)?(?:任何)?(?:的)?(?:图片|照片|图像|影像)"),
    re.compile(r"别(?:展示|显示|看|给|放|出)?(?:任何)?(?:的)?(?:图片|照片|图像|影像)"),
    re.compile(r"只要(?:文字|文本|说明|文字说明)"),
    re.compile(r"只看文字"),
    re.compile(r"不(?:要|用|需)(?:展示|显示|看)(?:任何)?(?:图片|照片|图像)"),
)

_SHORT_FOLLOWUP_PRONOUNS = ("那", "这", "它", "再", "还", "继续", "详细", "呢", "吗", "么")


@dataclass
class MultimodalConstraints:
    suppress_all: bool = False
    exclude_missions: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, Any]:
        return {
            "suppress_all": self.suppress_all,
            "exclude_missions": sorted(self.exclude_missions),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> MultimodalConstraints:
        if not data:
            return cls()
        missions = data.get("exclude_missions") or []
        return cls(
            suppress_all=bool(data.get("suppress_all")),
            exclude_missions=set(str(m) for m in missions),
        )


def merge_constraints(
    prev: MultimodalConstraints | None,
    new: MultimodalConstraints,
) -> MultimodalConstraints:
    base = prev or MultimodalConstraints()
    return MultimodalConstraints(
        suppress_all=base.suppress_all or new.suppress_all,
        exclude_missions=set(base.exclude_missions) | set(new.exclude_missions),
    )


def _text_mentions_apollo(text: str) -> bool:
    lower = text.lower()
    return any(t in lower or t in text for t in _APOLLO_GENERIC_TERMS)


def _text_mentions_apollo_12(text: str) -> bool:
    lower = text.lower()
    return any(t in lower or t in text for t in _APOLLO_12_TERMS)


def _text_mentions_apollo_17(text: str) -> bool:
    lower = text.lower()
    return any(t in lower or t in text for t in _APOLLO_17_TERMS)


def _text_mentions_images(text: str) -> bool:
    lower = text.lower()
    return any(t in lower or t in text for t in _IMAGE_TERMS)


def _has_negation(text: str) -> bool:
    return bool(_NEGATION_RE.search(text))


def _parse_single_text(text: str) -> MultimodalConstraints:
    constraints = MultimodalConstraints()
    if not text.strip():
        return constraints

    for pattern in _SUPPRESS_ALL_PATTERNS:
        if pattern.search(text):
            constraints.suppress_all = True
            return constraints

    if not _has_negation(text):
        return constraints

    mentions_apollo = _text_mentions_apollo(text)
    mentions_images = _text_mentions_images(text)

    if mentions_apollo and (mentions_images or "时期" in text or "时代" in text or "任务" in text):
        if _text_mentions_apollo_12(text) and not _text_mentions_apollo_17(text):
            constraints.exclude_missions.add("Apollo 12")
        elif _text_mentions_apollo_17(text) and not _text_mentions_apollo_12(text):
            constraints.exclude_missions.add("Apollo 17")
        else:
            constraints.exclude_missions.update({"Apollo 12", "Apollo 17"})
        return constraints

    if mentions_apollo and _has_negation(text):
        if _text_mentions_apollo_12(text) and not _text_mentions_apollo_17(text):
            constraints.exclude_missions.add("Apollo 12")
        elif _text_mentions_apollo_17(text) and not _text_mentions_apollo_12(text):
            constraints.exclude_missions.add("Apollo 17")
        else:
            constraints.exclude_missions.update({"Apollo 12", "Apollo 17"})

    if mentions_images and _has_negation(text) and not mentions_apollo:
        constraints.suppress_all = True

    return constraints


def _recent_user_texts(history: list[dict] | None, limit: int = 2) -> list[str]:
    if not history:
        return []
    texts: list[str] = []
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        content = (turn.get("content") or "").strip()
        if content:
            texts.append(content)
        if len(texts) >= limit:
            break
    return list(reversed(texts))


def parse_multimodal_constraints(
    query: str,
    history: list[dict] | None = None,
) -> MultimodalConstraints:
    """Parse negative multimodal constraints from current query and recent user turns."""
    merged = MultimodalConstraints()
    for text in _recent_user_texts(history, limit=2):
        merged = merge_constraints(merged, _parse_single_text(text))
    merged = merge_constraints(merged, _parse_single_text(query))
    return merged


def should_run_multimodal_search(constraints: MultimodalConstraints | None) -> bool:
    if constraints is None:
        return True
    return not constraints.suppress_all


def mm_task_params(
    constraints: MultimodalConstraints | None,
    *,
    top_k: int,
) -> dict[str, Any]:
    params: dict[str, Any] = {"top_k": top_k}
    if constraints and constraints.exclude_missions:
        params["exclude_missions"] = sorted(constraints.exclude_missions)
    return params


def apply_mm_constraints_to_tasks(
    tasks: list[dict[str, Any]],
    constraints: MultimodalConstraints | None,
) -> list[dict[str, Any]]:
    if not constraints:
        return tasks
    if constraints.suppress_all:
        return [t for t in tasks if t.get("task_type") != "multimodal_search"]
    if not constraints.exclude_missions:
        return tasks
    updated: list[dict[str, Any]] = []
    for task in tasks:
        if task.get("task_type") != "multimodal_search":
            updated.append(task)
            continue
        params = dict(task.get("params") or {})
        params["exclude_missions"] = sorted(constraints.exclude_missions)
        updated.append({**task, "params": params})
    return updated


def _is_apollo_asset(hit: dict[str, Any]) -> bool:
    mission = hit.get("mission")
    if mission in ("Apollo 12", "Apollo 17"):
        return True
    asset_url = str(hit.get("asset_url") or "")
    name = Path(asset_url).name.lower()
    return "apollo" in name or name.startswith("nasa-uap-vm")


def _mission_excluded(hit: dict[str, Any], exclude_missions: set[str]) -> bool:
    if not exclude_missions:
        return False
    mission = hit.get("mission")
    if mission and mission in exclude_missions:
        return True
    if _is_apollo_asset(hit):
        if "Apollo 12" in exclude_missions or "Apollo 17" in exclude_missions:
            if mission in exclude_missions:
                return True
            if mission is None:
                asset_url = str(hit.get("asset_url") or "").lower()
                if "apollo-12" in asset_url or "apollo-17" in asset_url:
                    if "Apollo 12" in exclude_missions and "apollo-12" in asset_url:
                        return True
                    if "Apollo 17" in exclude_missions and "apollo-17" in asset_url:
                        return True
                if "Apollo 12" in exclude_missions and "apollo-12" in asset_url:
                    return True
                if "Apollo 17" in exclude_missions and "apollo-17" in asset_url:
                    return True
    return False


def filter_multimodal_hits(
    hits: list[dict[str, Any]],
    constraints: MultimodalConstraints | None,
) -> list[dict[str, Any]]:
    if not constraints or constraints.suppress_all:
        return []
    if not constraints.exclude_missions:
        return hits
    return [h for h in hits if not _mission_excluded(h, constraints.exclude_missions)]


def constraints_summary(constraints: MultimodalConstraints | None) -> str | None:
    if constraints is None:
        return None
    parts: list[str] = []
    if constraints.suppress_all:
        parts.append("不要展示任何图片")
    if constraints.exclude_missions:
        parts.append("排除任务图片: " + ", ".join(sorted(constraints.exclude_missions)))
    return "；".join(parts) if parts else None


def is_short_followup(query: str) -> bool:
    text = query.strip()
    if not text:
        return False
    if any(p in text for p in _SHORT_FOLLOWUP_PRONOUNS):
        return True
    if len(text) <= 20 and any("\u4e00" <= c <= "\u9fff" for c in text):
        return True
    return False
