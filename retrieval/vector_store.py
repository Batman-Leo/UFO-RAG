from __future__ import annotations

import uuid
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from config.settings import settings
from etl.chunker import TextChunk
from etl.embedder import embed_query, embed_texts


@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    mode = settings.qdrant_mode
    if mode == "local":
        settings.qdrant_local_path.mkdir(parents=True, exist_ok=True)
        return QdrantClient(path=str(settings.qdrant_local_path))
    if mode == "server":
        return QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    raise ValueError(f"Unknown QDRANT_MODE: {mode!r} (use 'local' or 'server')")


class VectorStore:
    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        collection: str | None = None,
        mode: str | None = None,
        local_path: Path | None = None,
        client: QdrantClient | None = None,
    ):
        self.mode = mode or settings.qdrant_mode
        self.host = host or settings.qdrant_host
        self.port = port or settings.qdrant_port
        self.collection = collection or settings.qdrant_collection
        self.local_path = local_path or settings.qdrant_local_path
        self.client = client or get_qdrant_client()

    def ensure_collection(self, vector_size: int | None = None) -> None:
        if self.client.collection_exists(self.collection):
            return
        size = vector_size or self._probe_vector_size()
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=qmodels.VectorParams(
                size=size,
                distance=qmodels.Distance.COSINE,
            ),
        )

    def _probe_vector_size(self) -> int:
        sample = embed_texts(["dimension probe"])
        return len(sample[0])

    def recreate_collection(self) -> None:
        """Drop and recreate the vector collection (required after re-chunking)."""
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.ensure_collection()

    def upsert_chunks(self, chunks: list[TextChunk]) -> None:
        if not chunks:
            return
        texts = [c.text for c in chunks]
        vectors = embed_texts(texts)
        points = []
        for chunk, vector in zip(chunks, vectors):
            payload = asdict(chunk)
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{chunk.doc_id}:{chunk.chunk_index}"))
            points.append(
                qmodels.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            )
        self.client.upsert(collection_name=self.collection, points=points)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        corpus: str | None = None,
    ) -> list[dict[str, Any]]:
        vector = embed_query(query)
        query_filter = None
        if corpus:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="corpus",
                        match=qmodels.MatchValue(value=corpus),
                    )
                ]
            )
        response = self.client.query_points(
            collection_name=self.collection,
            query=vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        results = []
        for hit in response.points:
            payload = hit.payload or {}
            results.append(
                {
                    "score": hit.score,
                    "text": payload.get("text", ""),
                    "source": payload.get("source"),
                    "page": payload.get("page"),
                    "doc_id": payload.get("doc_id"),
                    "corpus": payload.get("corpus"),
                    "chunk_index": payload.get("chunk_index"),
                    "has_redactions": payload.get("has_redactions", False),
                    "metadata": payload.get("metadata") or {},
                }
            )
        return results

    def count(self) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        info = self.client.get_collection(self.collection)
        return info.points_count or 0
