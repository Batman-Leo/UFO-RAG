"""Compatibility shims so ragas can import with modern langchain-community.

Ragas 0.4.x still imports ChatVertexAI from
``langchain_community.chat_models.vertexai``, which was removed when Vertex AI
moved to ``langchain-google-vertexai``. We only need a stub for isinstance
checks — eval uses DeepSeek/OpenAI, not Vertex AI.
"""

from __future__ import annotations

import sys
import types


def ensure_ragas_importable() -> None:
    mod_name = "langchain_community.chat_models.vertexai"
    if mod_name in sys.modules:
        return
    try:
        from langchain_community.chat_models.vertexai import ChatVertexAI  # noqa: F401

        return
    except (ImportError, ModuleNotFoundError):
        pass

    try:
        from langchain_google_vertexai import ChatVertexAI  # type: ignore
    except ImportError:

        class ChatVertexAI:  # type: ignore[no-redef]
            """Stub when Vertex AI integration is not installed."""

            pass

    shim = types.ModuleType(mod_name)
    shim.ChatVertexAI = ChatVertexAI
    sys.modules[mod_name] = shim
