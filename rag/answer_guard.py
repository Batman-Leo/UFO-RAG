from __future__ import annotations

import re

_DENIAL_PATTERNS = (
    re.compile(
        r"根据我的系统设定，[^。\n]{0,120}(?:无法|不能)[^。\n]{0,80}(?:显示|展示|生成|传输)[^。\n]{0,40}图片[^。\n]*。?",
        re.IGNORECASE,
    ),
    re.compile(
        r"我是一个基于文本的\s*RAG[^。\n]{0,120}。?",
        re.IGNORECASE,
    ),
    re.compile(
        r"抱歉，我无法直接显示图片[^。\n]*。?",
        re.IGNORECASE,
    ),
    re.compile(
        r"作为(?:一个)?(?:文本|文字)(?:型|式)?(?:的)?(?:RAG|问答)?助手[^。\n]{0,80}(?:无法|不能)[^。\n]{0,60}图片[^。\n]*。?",
        re.IGNORECASE,
    ),
)


def strip_image_denial(text: str) -> str:
    """Remove LLM boilerplate that denies image display capability."""
    if not text:
        return text
    result = text
    for pattern in _DENIAL_PATTERNS:
        result = pattern.sub("", result)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()
