import pytest


def test_system_prompt_distinguishes_corpus_from_document_opinion():
    from rag.generator import SYSTEM_PROMPT

    assert "语料类型" in SYSTEM_PROMPT or "严禁混淆" in SYSTEM_PROMPT
    assert "官方解密文档中的作者个人推测" in SYSTEM_PROMPT or "温顺的化学火星人" in SYSTEM_PROMPT
    assert "禁止" in SYSTEM_PROMPT and "观点语料" in SYSTEM_PROMPT


@pytest.mark.asyncio
async def test_stream_answer_includes_chat_history(monkeypatch):
    captured: dict = {}

    class FakeDelta:
        def __init__(self, content):
            self.content = content

    class FakeChoice:
        def __init__(self, content):
            self.delta = FakeDelta(content)

    class FakeChunk:
        def __init__(self, content):
            self.choices = [FakeChoice(content)]

    class FakeStream:
        def __init__(self):
            self._chunks = [FakeChunk("ok")]

        def __aiter__(self):
            return self

        async def __anext__(self):
            if not self._chunks:
                raise StopAsyncIteration
            return self._chunks.pop(0)

    class FakeCompletions:
        async def create(self, **kwargs):
            captured.update(kwargs)
            return FakeStream()

    class FakeChat:
        completions = FakeCompletions()

    class FakeClient:
        chat = FakeChat()

    from rag import generator

    monkeypatch.setattr(generator.settings, "openai_api_key", "test-key")
    monkeypatch.setattr(generator.settings, "deepseek_api_key", "")
    monkeypatch.setattr(generator, "_llm_client", lambda: FakeClient())

    history = [
        {"role": "user", "content": "你包含了哪些外星文明？"},
        {"role": "assistant", "content": "系统包含小灰人等。"},
    ]
    tokens = []
    async for token in generator.stream_answer(
        "就没有包含您之前提问的历史记录",
        [{"text": "ctx", "corpus": "opinion", "score": 1.0}],
        [{"index": 1, "source": "x", "locator": "", "excerpt": "ctx", "confidence": "观点/流派"}],
        intent_type="corpus_meta",
        chat_history=history,
    ):
        tokens.append(token)

    messages = captured["messages"]
    assert messages[0]["role"] == "system"
    assert "严禁混淆" in messages[0]["content"] or "语料类型" in messages[0]["content"]
    assert messages[1]["content"] == history[0]["content"]
    assert messages[2]["content"] == history[1]["content"]
    assert messages[-1]["role"] == "user"
    assert "就没有包含" in messages[-1]["content"]
    assert "勿称作观点语料" in messages[-1]["content"]
    assert "".join(tokens) == "ok"
