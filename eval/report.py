from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _mean(values: list[float | None]) -> float | None:
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def aggregate_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "count": len(results),
        "errors": sum(1 for r in results if r.get("error")),
        "latency_ms_mean": _mean([r.get("latency_ms") for r in results]),
        "citation_accuracy_mean": _mean([r.get("citation_accuracy") for r in results]),
        "lexical_overlap_mean": _mean([r.get("lexical_overlap") for r in results]),
        "faithfulness_mean": _mean([r.get("faithfulness") for r in results]),
        "answer_relevancy_mean": _mean([r.get("answer_relevancy") for r in results]),
        "context_precision_mean": _mean([r.get("context_precision") for r in results]),
        "context_recall_mean": _mean([r.get("context_recall") for r in results]),
    }


def comparison_markdown(summaries: dict[str, dict[str, Any]]) -> str:
    experiments = sorted(summaries.keys())
    metrics = [
        ("citation_accuracy_mean", "Citation Acc"),
        ("lexical_overlap_mean", "Lexical F1 (zh GT)"),
        ("faithfulness_mean", "Faithfulness"),
        ("answer_relevancy_mean", "Answer Rel."),
        ("context_precision_mean", "Ctx Precision"),
        ("context_recall_mean", "Ctx Recall"),
        ("latency_ms_mean", "Latency ms"),
    ]

    lines = ["# P5 实验对比表", ""]
    header = "| 实验 | " + " | ".join(label for _, label in metrics) + " |"
    sep = "| --- | " + " | ".join("---" for _ in metrics) + " |"
    lines.extend([header, sep])

    for exp in experiments:
        s = summaries[exp]
        count = s.get("count")
        display = f"{exp}（{count}）" if count else exp
        cells = [display]
        for key, _ in metrics:
            val = s.get(key)
            if val is None:
                cells.append("—")
            elif key == "latency_ms_mean":
                cells.append(f"{val:.0f}")
            else:
                cells.append(f"{val:.3f}")
        lines.append("| " + " | ".join(cells) + " |")

    lines.extend(["", f"*生成自 eval/results/，共 {len(experiments)} 个实验。*"])
    label_lines = [
        f"- **{exp}**：{summaries[exp].get('label', '—')}"
        for exp in experiments
        if summaries[exp].get("label")
    ]
    if label_lines:
        lines.extend(["", "## 实验配置", ""] + label_lines)
    return "\n".join(lines)


def save_run_outputs(
    out_dir: Path,
    experiment: str,
    results: list[dict[str, Any]],
    summary: dict[str, Any],
    *,
    name_suffix: str = "",
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{experiment}{name_suffix}"
    (out_dir / f"{stem}_details.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out_dir / f"{stem}_metrics.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
