from agents.router import classify_intent, decompose_tasks
from retrieval.corpus_inventory import build_inventory_hits
from rag.query_rewrite import rewrite_for_retrieval


class TestCorpusMetaRouter:
    def test_corpus_meta_intent(self):
        intent, reason = classify_intent("你包含了哪些外星文明？")
        assert intent == "corpus_meta"
        assert "语料" in reason

    def test_corpus_meta_decompose(self):
        intent, _ = classify_intent("系统收录了哪些语料？")
        tasks = decompose_tasks("系统收录了哪些语料？", intent)
        assert len(tasks) == 1
        assert tasks[0]["task_type"] == "corpus_inventory"

    def test_ambiguous_defaults_fact_check_not_hybrid(self):
        intent, _ = classify_intent("TIC TAC 目击事件经过")
        assert intent == "fact_check"
        tasks = decompose_tasks("TIC TAC 目击事件经过", intent)
        assert len(tasks) == 1
        assert tasks[0]["corpus"] == "declassified"

    def test_apollo_content_not_corpus_meta(self):
        """Document content questions must not hit corpus_inventory."""
        for query in (
            "阿波罗 17 号科学汇报里有哪些实验或科学讨论？",
            "阿波罗 17 号技术汇报与科学汇报有什么区别？",
            "阿波罗 17 号任务转录稿里是否讨论了 UFO 或异常目视观测？",
        ):
            intent, _ = classify_intent(query)
            assert intent == "fact_check", query
            tasks = decompose_tasks(query, intent)
            assert tasks[0]["task_type"] == "vector_search"
            assert tasks[0]["corpus"] == "declassified"

    def test_opinion_content_not_corpus_meta(self):
        """Opinion content questions mentioning 语料 must route to opinion."""
        cases = (
            ("巴夏是谁？在语料中如何介绍？", "opinion"),
            ("爬虫族（Reptilians）在观点语料中的特点是什么？", "opinion"),
            ("天狼星人与 Dogon 传说在语料中如何关联？", "opinion"),
            ("语料如何标注 opinion 来源的可信度？", "opinion"),
            ("bashar 语料是否应作为官方 UFO 证据？", "opinion"),
            ("DoW 解密邮件与 NASA 解密汇报在语料中如何区分？", "fact_check"),
        )
        for query, expected in cases:
            intent, _ = classify_intent(query)
            assert intent == expected, f"{query!r} -> {intent}, want {expected}"

    def test_graph_not_corpus_meta(self):
        intent, _ = classify_intent("图谱中有哪些外星种族节点？")
        assert intent == "graph_query"
        intent, _ = classify_intent("Western US Orbs 事件在语料中对应什么？")
        assert intent == "graph_query"

    def test_vector_tasks_include_reranker_flag(self):
        intent, _ = classify_intent("解密文件里关于51区的内容")
        tasks = decompose_tasks("解密文件里关于51区的内容", intent)
        assert tasks[0]["params"].get("use_reranker") is True


class TestCorpusInventory:
    def test_build_inventory_hits(self):
        hits = build_inventory_hits()
        assert len(hits) >= 2
        corpora = {h["corpus"] for h in hits}
        assert "declassified" in corpora
        assert "opinion" in corpora
        opinion_hit = next(h for h in hits if h["corpus"] == "opinion")
        assert "小灰人" in opinion_hit["text"] or "Greys" in opinion_hit["text"]


class TestQueryRewrite:
    def test_rewrite_followup(self):
        history = [
            {"role": "user", "content": "你包含了哪些外星文明？"},
            {"role": "assistant", "content": "系统包含…"},
        ]
        rewritten = rewrite_for_retrieval(
            "就没有包含您之前提问的历史记录",
            history,
        )
        assert "外星文明" in rewritten

    def test_no_rewrite_without_markers(self):
        history = [{"role": "user", "content": "foo"}]
        assert rewrite_for_retrieval("bar", history) == "bar"
