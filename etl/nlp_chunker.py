from __future__ import annotations

import re
from typing import Callable

from config.settings import settings

_CJK_SENTENCE = re.compile(r"(?<=[。！？!?])\s*")


_tokenizer_instance = None
_tokenizer_unavailable = False


def count_tokens(text: str) -> int:
    tok = _get_tokenizer()
    if tok is not None:
        return len(tok.encode(text, add_special_tokens=False))
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    latin = len(text) - cjk
    return max(1, int(cjk * 0.7 + latin / 4))


def _get_tokenizer():
    global _tokenizer_instance, _tokenizer_unavailable
    if _tokenizer_unavailable:
        return None
    if _tokenizer_instance is not None:
        return _tokenizer_instance
    try:
        from transformers import AutoTokenizer

        _tokenizer_instance = AutoTokenizer.from_pretrained(
            settings.embedding_model,
            local_files_only=True,
        )
    except Exception:
        try:
            from transformers import AutoTokenizer

            _tokenizer_instance = AutoTokenizer.from_pretrained(settings.embedding_model)
        except Exception:
            _tokenizer_unavailable = True
            return None
    return _tokenizer_instance


def split_sentences(text: str) -> list[str]:
    """Sentence boundaries without mid-sentence cuts."""
    text = text.strip()
    if not text:
        return []

    if _cjk_ratio(text) > 0.15:
        parts = [p.strip() for p in _CJK_SENTENCE.split(text) if p.strip()]
        if parts:
            return parts

    protected = text
    try:
        import spacy

        try:
            nlp = spacy.load("en_core_web_sm")
            doc = nlp(protected)
            sents = [s.text.strip() for s in doc.sents if s.text.strip()]
            if sents:
                return sents
        except OSError:
            pass
    except ImportError:
        pass

    try:
        import nltk

        try:
            from nltk.tokenize import sent_tokenize

            sents = sent_tokenize(protected.replace("\n", " "))
            return [s.strip() for s in sents if s.strip()]
        except LookupError:
            nltk.download("punkt_tab", quiet=True)
            from nltk.tokenize import sent_tokenize

            sents = sent_tokenize(protected.replace("\n", " "))
            return [s.strip() for s in sents if s.strip()]
    except ImportError:
        pass

    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", protected)
    return [p.strip() for p in parts if p.strip()]


def _cjk_ratio(text: str) -> float:
    if not text:
        return 0.0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return cjk / len(text)


def chunk_text_by_sentences(
    text: str,
    *,
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
    min_tokens: int | None = None,
    length_function: Callable[[str], int] | None = None,
) -> list[str]:
    """Greedy sentence merge up to token budget with overlap."""
    size = chunk_size_tokens or settings.chunk_size_tokens
    overlap = chunk_overlap_tokens or settings.chunk_overlap_tokens
    min_tok = min_tokens or settings.chunk_min_tokens
    tok_len = length_function or count_tokens

    sentences = split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0

    def flush() -> None:
        nonlocal current, current_tokens
        if not current:
            return
        piece = " ".join(current).strip()
        if piece and tok_len(piece) >= min_tok:
            chunks.append(piece)
        elif piece and not chunks:
            chunks.append(piece)

    for sent in sentences:
        st = tok_len(sent)
        if st > size and not current:
            chunks.append(sent)
            continue
        if current_tokens + st > size and current:
            flush()
            if overlap > 0 and chunks:
                tail: list[str] = []
                tail_tokens = 0
                for prev in reversed(current):
                    pt = tok_len(prev)
                    if tail_tokens + pt > overlap:
                        break
                    tail.insert(0, prev)
                    tail_tokens += pt
                current = tail
                current_tokens = tail_tokens
            else:
                current = []
                current_tokens = 0
        current.append(sent)
        current_tokens += st

    flush()
    return chunks


_HEADER_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def split_markdown_into_blocks(text: str) -> list[tuple[str | None, str]]:
    """Split markdown on # / ## / ### headers into (heading, body) blocks."""
    body = text
    if body.startswith("---"):
        end = body.find("---", 3)
        if end != -1:
            body = body[end + 3 :].lstrip()

    matches = list(_HEADER_RE.finditer(body))
    if not matches:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        return [(None, p) for p in paragraphs] if paragraphs else [(None, body.strip())]

    blocks: list[tuple[str | None, str]] = []
    if matches[0].start() > 0:
        pre = body[: matches[0].start()].strip()
        if pre:
            blocks.append((None, pre))

    for i, match in enumerate(matches):
        heading = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        section = body[start:end].strip()
        if section:
            blocks.append((heading, section))
        elif heading:
            blocks.append((heading, ""))
    return blocks or [(None, body.strip())]
