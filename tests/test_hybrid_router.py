from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agents.llm_router import build_sub_tasks_from_tool_calls, route_with_llm
from agents.router import _try_fast_path, route_query


def _tool_call(name: str, arguments: str):
    return SimpleNamespace(
        function=SimpleNamespace(name=name, arguments=arguments),
    )


class TestFastPath:
    def test_corpus_meta_fast_path(self):
        decision = _try_fast_path("你包含了哪些外星文明？")
        assert decision is not None
        assert decision.route_method == "fast"
        assert decision.intent_type == "corpus_meta"
        assert decision.sub_tasks[0]["task_type"] == "corpus_inventory"

    def test_opinion_entity_fast_path(self):
        decision = _try_fast_path("巴夏关于2026年大事件的预言")
        assert decision is not None
        assert decision.intent_type == "opinion"
        assert decision.sub_tasks[0]["corpus"] == "opinion"

    def test_hybrid_not_fast_path(self):
        decision = _try_fast_path("罗斯威尔官方记录和巴夏说法有何不同")
        assert decision is None

    def test_ambiguous_not_fast_path(self):
        decision = _try_fast_path("罗斯威尔事件目击经过")
        assert decision is None

    def test_multimodal_photo_fast_path(self):
        decision = _try_fast_path("有没有官方 UAP 照片")
        assert decision is not None
        assert decision.route_method == "fast"
        assert decision.intent_type == "multimodal"

    def test_photo_count_goes_inventory_not_clip(self):
        decision = _try_fast_path("有多少照片")
        assert decision is not None
        assert decision.intent_type == "corpus_meta"
        assert decision.sub_tasks[0]["task_type"] == "corpus_inventory"

    def test_year_photo_still_multimodal(self):
        decision = _try_fast_path("有没有1996年的官方照片")
        assert decision is not None
        assert decision.intent_type == "multimodal"


class TestToolCallParsing:
    def test_single_declassified(self):
        tasks, names = build_sub_tasks_from_tool_calls(
            [_tool_call("search_declassified", '{"query": "格鲁吉亚 UFO 电报"}')],
            fallback_query="fallback",
        )
        assert names == ["search_declassified"]
        assert tasks[0]["corpus"] == "declassified"
        assert tasks[0]["params"]["use_reranker"] is True

    def test_hybrid_tools(self):
        tasks, names = build_sub_tasks_from_tool_calls(
            [
                _tool_call("search_declassified", '{"query": "官方解密"}'),
                _tool_call("search_opinion", '{"query": "巴夏说法"}'),
            ],
            fallback_query="q",
        )
        assert set(names) == {"search_declassified", "search_opinion"}
        corpora = {t["corpus"] for t in tasks}
        assert corpora == {"declassified", "opinion"}

    def test_multimodal_tool(self):
        tasks, names = build_sub_tasks_from_tool_calls(
            [_tool_call("search_multimodal", '{"query": "官方 UAP 照片"}')],
            fallback_query="q",
        )
        assert names == ["search_multimodal"]
        assert tasks[0]["task_type"] == "multimodal_search"

    def test_empty_query_uses_fallback(self):
        tasks, _ = build_sub_tasks_from_tool_calls(
            [_tool_call("search_opinion", "{}")],
            fallback_query="原始问题",
        )
        assert tasks[0]["query"] == "原始问题"


class TestHybridRouteQuery:
    def test_rules_fallback_without_api_key(self, monkeypatch):
        monkeypatch.setattr("agents.router.llm_routing_available", lambda: False)
        decision = route_query("这个目击报告里物体看起来是什么形状的")
        assert decision.route_method == "rules"
        assert decision.intent_type == "multimodal"

    def test_fast_path_skips_llm(self, monkeypatch):
        called = {"llm": False}

        def _fail_llm(*_a, **_k):
            called["llm"] = True
            raise AssertionError("LLM should not be called")

        monkeypatch.setattr("agents.router.route_with_llm", _fail_llm)
        monkeypatch.setattr("agents.router.llm_routing_available", lambda: True)
        decision = route_query("你包含了哪些外星文明？")
        assert decision.route_method == "fast"
        assert not called["llm"]

    @patch("agents.llm_router._openai_client")
    def test_llm_route_multimodal(self, mock_client_factory, monkeypatch):
        monkeypatch.setattr("agents.router.llm_routing_available", lambda: True)

        mock_message = SimpleNamespace(
            content="用户询问官方 UAP 图片",
            tool_calls=[
                _tool_call(
                    "search_multimodal",
                    '{"query": "官方 UAP 照片"}',
                ),
            ],
        )
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=mock_message)],
        )
        mock_client_factory.return_value = mock_client

        decision = route_query("这个目击报告里物体看起来是什么形状的？")
        assert decision.route_method == "llm"
        assert decision.intent_type == "multimodal"
        assert decision.sub_tasks[0]["task_type"] == "multimodal_search"
        call_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert call_kwargs.get("tool_choice") == "required"

    @patch("agents.llm_router._openai_client")
    def test_llm_failure_falls_back_to_rules(self, mock_client_factory, monkeypatch):
        monkeypatch.setattr("agents.router.llm_routing_available", lambda: True)
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("timeout")
        mock_client_factory.return_value = mock_client

        decision = route_query("罗斯威尔事件目击经过")
        assert decision.route_method == "rules"
        assert decision.intent_type == "fact_check"

    @patch("agents.llm_router._openai_client")
    def test_llm_hybrid_dual_tools(self, mock_client_factory, monkeypatch):
        monkeypatch.setattr("agents.router.llm_routing_available", lambda: True)
        mock_message = SimpleNamespace(
            content="对比官方与观点",
            tool_calls=[
                _tool_call("search_declassified", '{"query": "罗斯威尔 官方"}'),
                _tool_call("search_opinion", '{"query": "巴夏 罗斯威尔"}'),
            ],
        )
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=mock_message)],
        )
        mock_client_factory.return_value = mock_client

        decision = route_query("罗斯威尔官方记录和巴夏说法有何不同")
        assert decision.route_method == "llm"
        assert decision.intent_type == "hybrid"
        assert len(decision.sub_tasks) == 2


class TestRouteWithLlmDirect:
    @patch("agents.llm_router._openai_client")
    def test_opinion_content_via_llm(self, mock_client_factory):
        mock_message = SimpleNamespace(
            content="",
            tool_calls=[
                _tool_call(
                    "search_opinion",
                    '{"query": "爬虫族 Reptilians aliens.md 特点"}',
                ),
            ],
        )
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=mock_message)],
        )
        mock_client_factory.return_value = mock_client

        decision = route_with_llm("爬虫族在观点语料中的特点是什么？")
        assert decision.intent_type == "opinion"
        assert decision.tool_names == ["search_opinion"]
