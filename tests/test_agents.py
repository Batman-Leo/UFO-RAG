from agents.fact_checker import _results_to_hits
from agents.retrieval import _execute_sub_task, _hit_to_result
from agents.router import classify_intent, decompose_tasks
from agents.state import SubTask


class TestRetrievalSubTask:
    def test_vector_search_passes_reranker_flag(self, monkeypatch):
        captured: dict = {}

        def fake_vector_search(query, corpus=None, top_k=5, use_reranker=True):
            captured["use_reranker"] = use_reranker
            return []

        monkeypatch.setattr("agents.retrieval.vector_search", fake_vector_search)
        task = SubTask(
            task_id="t1",
            task_type="vector_search",
            corpus="declassified",
            query="格鲁吉亚 UFO",
            params={"top_k": 5, "use_reranker": True},
        )
        _execute_sub_task(task)
        assert captured["use_reranker"] is True


class TestRouter:
    def test_fact_check_intent(self):
        intent, _ = classify_intent("解密文件里关于51区的内容")
        assert intent == "fact_check"
        tasks = decompose_tasks("解密文件里关于51区的内容", intent)
        assert len(tasks) == 1
        assert tasks[0]["corpus"] == "declassified"

    def test_opinion_intent(self):
        intent, _ = classify_intent("巴夏关于2026年大事件的预言")
        assert intent == "opinion"
        tasks = decompose_tasks("巴夏关于2026年大事件的预言", intent)
        assert tasks[0]["corpus"] == "opinion"

    def test_opinion_intent_typo(self):
        intent, reason = classify_intent("巴峡到底是谁？你觉得他是骗子吗？")
        assert intent == "opinion"
        assert "巴夏" in reason
        tasks = decompose_tasks("巴峡到底是谁？你觉得他是骗子吗？", intent)
        assert tasks[0]["corpus"] == "opinion"

    def test_default_fact_check_when_ambiguous(self):
        intent, _ = classify_intent("罗斯威尔事件目击经过")
        assert intent == "fact_check"
        tasks = decompose_tasks("罗斯威尔事件目击经过", intent)
        assert len(tasks) == 1
        assert tasks[0]["corpus"] == "declassified"

    def test_hybrid_intent(self):
        intent, _ = classify_intent("罗斯威尔官方记录和巴夏说法有何不同")
        assert intent == "hybrid"
        tasks = decompose_tasks("罗斯威尔官方记录和巴夏说法有何不同", intent)
        corpora = {t["corpus"] for t in tasks}
        assert corpora == {"declassified", "opinion"}

    def test_graph_query_intent(self):
        intent, _ = classify_intent("哪些解密文件同时提到海军和罗斯威尔")
        assert intent == "graph_query"

    def test_multimodal_intent(self):
        intent, _ = classify_intent("有没有官方 UAP 照片")
        assert intent == "multimodal"

    def test_strong_multimodal_modern_uap_images(self):
        intent, _ = classify_intent("有没有近几年拍的现代官方 UAP 图像？不要阿波罗那种老照片")
        assert intent == "multimodal"

    def test_strong_multimodal_sept_2023_photo(self):
        intent, _ = classify_intent("2023 年 9 月那次 UAP 目击有相关图片吗？")
        assert intent == "multimodal"

    def test_strong_graph_moon_docs(self):
        intent, _ = classify_intent("月球这个地点被哪些解密文件提及？")
        assert intent == "graph_query"

    def test_multimodal_asset_url_propagates(self):
        task = SubTask(
            task_id="t1",
            task_type="multimodal_search",
            corpus="all",
            query="x",
            params={},
        )
        hit = {
            "text": "caption",
            "source": "DoW",
            "corpus": "multimodal",
            "asset_url": "data/assets/images/example.jpg",
            "agency": "Department of War",
            "title": "Example",
            "source_corpus": "declassified",
            "score": 0.9,
        }
        result = _hit_to_result(task, hit, source_type="multimodal")
        hits = _results_to_hits([result])
        assert hits[0]["asset_url"] == "data/assets/images/example.jpg"
        assert hits[0]["agency"] == "Department of War"

    def test_hybrid_with_photo_adds_multimodal_task(self):
        query = "罗斯威尔官方记录和巴夏说法有何不同，有相关照片吗"
        intent, _ = classify_intent(query)
        assert intent == "hybrid"
        tasks = decompose_tasks(query, intent)
        task_types = {t["task_type"] for t in tasks}
        assert "vector_search" in task_types
        assert "multimodal_search" in task_types
