from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.experiments import EXPERIMENTS, get_experiment
from eval.generate_eval_set import generate_eval_set, save_eval_set
from eval.metrics import citation_accuracy, lexical_overlap
from eval.report import aggregate_results, comparison_markdown
from eval.retrieval_runner import retrieve_for_experiment


class TestEvalSetGeneration:
    def test_generate_100_items_with_quotas(self):
        items = generate_eval_set(seed=42)
        assert len(items) == 100
        counts: dict[str, int] = {}
        for item in items:
            counts[item["intent_type"]] = counts.get(item["intent_type"], 0) + 1
        assert counts["fact_check"] == 25
        assert counts["opinion"] == 20
        assert counts["multimodal"] == 10
        assert counts["graph_query"] == 25
        assert counts["hybrid"] == 15
        assert counts["corpus_meta"] == 5

    def test_no_internal_corpus_names_in_questions(self):
        items = generate_eval_set(seed=42)
        banned = ("aliens.md", "bashar.md", "multimodal 语料", "aliens 汇编")
        for item in items:
            q = item["question"]
            for phrase in banned:
                assert phrase not in q, q

    def test_ground_truth_is_long_form_golden_answer(self):
        """每条 ground_truth 必须是完整段落黄金答案（Ctx Recall / Answer Correctness 用）。"""
        items = generate_eval_set(seed=42)
        for item in items:
            gt = item["ground_truth"]
            assert len(gt) >= 60, f"{item['id']} ground_truth too short: {gt!r}"
            assert "。" in gt, f"{item['id']} ground_truth not a full sentence: {gt!r}"

    def test_save_and_load_roundtrip(self, tmp_path: Path):
        items = generate_eval_set(seed=1)[:3]
        path = tmp_path / "eval_set.json"
        save_eval_set(path, items)
        loaded = json.loads(path.read_text(encoding="utf-8"))
        assert len(loaded) == 3
        assert loaded[0]["question"]


class TestMetrics:
    def test_citation_accuracy_hit(self):
        item = {"relevant_doc_ids": ["059uap00011", "bashar"]}
        hits = [{"doc_id": "059uap00011", "text": "x"}]
        assert citation_accuracy(item, hits) == 0.5

    def test_lexical_overlap(self):
        assert lexical_overlap("格鲁吉亚 UFO 电报", "格鲁吉亚 UFO 事件") > 0.3


class TestRetrievalRunner:
    def test_corpus_meta_fast_path(self):
        spec = get_experiment("E2")
        item = {
            "id": "t1",
            "question": "你包含了哪些外星文明？",
            "ground_truth": "…",
            "intent_type": "corpus_meta",
        }
        hits, debug = retrieve_for_experiment(spec, item)
        assert len(hits) >= 2
        assert debug.get("intent_type") == "corpus_meta"

    def test_e1_vs_e2_specs(self):
        e1 = get_experiment("E1")
        assert e1.reranker is True
        assert e1.global_baseline is True
        assert get_experiment("E2").full_pipeline is True
        assert get_experiment("E2").use_graph is True
        e3 = get_experiment("E3")
        assert e3.full_pipeline is True
        assert e3.use_graph is False


class TestE3Ablation:
    def test_decompose_graph_query_without_graph_uses_vector(self):
        from agents.router import decompose_tasks

        with_graph = decompose_tasks("哪些文件提到了巴夏？", "graph_query", use_graph=True)
        assert any(t["task_type"] == "graph_query" for t in with_graph)

        no_graph = decompose_tasks("哪些文件提到了巴夏？", "graph_query", use_graph=False)
        assert no_graph
        assert all(t["task_type"] == "vector_search" for t in no_graph)
        assert {t["corpus"] for t in no_graph} == {"declassified", "opinion"}

    def test_intent_filter_selects_graph_query_only(self):
        from eval.generate_eval_set import generate_eval_set

        items = generate_eval_set(seed=42)
        gq = [i for i in items if i.get("intent_type") == "graph_query"]
        assert len(gq) == 25


class TestRagasCompat:
    def test_ragas_importable_with_shim(self):
        from eval.ragas_compat import ensure_ragas_importable

        ensure_ragas_importable()
        from ragas import evaluate  # noqa: F401


class TestReport:
    def test_comparison_table(self):
        summaries = {
            "E1": {"citation_accuracy_mean": 0.6, "latency_ms_mean": 200.0},
            "E2": {"citation_accuracy_mean": 0.7, "latency_ms_mean": 300.0},
        }
        md = comparison_markdown(summaries)
        assert "E1" in md and "E2" in md
        agg = aggregate_results([{"citation_accuracy": 1.0, "latency_ms": 10}])
        assert agg["citation_accuracy_mean"] == 1.0


class TestMergeResults:
    def test_shard_items_even_split(self):
        from eval.merge_results import merge_results_by_eval_order, shard_items

        items = [{"id": f"i{n}", "question": "q", "ground_truth": "g"} for n in range(10)]
        shards = [shard_items(items, k, 4) for k in range(4)]
        assert sum(len(s) for s in shards) == 10
        merged = merge_results_by_eval_order(items, shards)
        assert [r["id"] for r in merged] == [f"i{n}" for n in range(10)]

    def test_parse_shard(self):
        from eval.merge_results import parse_shard

        assert parse_shard("0/4") == (0, 4)
        with pytest.raises(ValueError):
            parse_shard("4/4")
