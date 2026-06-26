from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from config.settings import settings


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    return SentenceTransformer(
        settings.embedding_model,
        device=settings.embedding_device,
    )


def embed_texts(texts: list[str], batch_size: int = 32) -> list[list[float]]:
    if not texts:
        return []
    model = get_embedding_model()
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=len(texts) > 10,
    )
    return vectors.tolist()


@lru_cache(maxsize=128)
def _cached_embed_query(normalized: str) -> tuple[float, ...]:
    return tuple(embed_texts([normalized])[0])


def embed_query(text: str) -> list[float]:
    normalized = text.strip().lower()
    return list(_cached_embed_query(normalized))
