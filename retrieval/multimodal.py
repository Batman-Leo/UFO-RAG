from __future__ import annotations

import math
import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

from qdrant_client.http import models as qmodels

from config.settings import settings
from etl.image_extract import ImageAsset
from rag.source_links import resolve_hit_source_url
from retrieval.vector_store import get_qdrant_client

_QUERY_SHAPE_TERMS: dict[str, tuple[str, ...]] = {
    "cigar": ("雪茄", "cigar", "雪茄形", "雪茄状", "雪茄型"),
    "ellipsoid": ("椭圆", "ellipsoid", "椭球", "椭球形"),
    "tic_tac": ("tic tac", "tic-tac", "tictac", "tic_tac"),
}

_MISSION_TERMS: dict[str, tuple[str, ...]] = {
    "Apollo 12": ("apollo 12", "阿波罗12", "阿波罗 12", "apollo12"),
    "Apollo 17": ("apollo 17", "阿波罗17", "阿波罗 17", "apollo17"),
    "STS-80": (
        "sts-80",
        "sts 80",
        "sts80",
        "sts－80",
        "哥伦比亚号",
        "columbia",
        "space shuttle columbia",
    ),
}

_YEAR_RE = re.compile(r"(?:19|20)\d{2}")

_MODERN_QUERY_TERMS: tuple[str, ...] = (
    "现代",
    "近期",
    "近年",
    "最近",
    "新时代",
    "近年拍",
    "新拍",
    "modern",
    "recent",
    "contemporary",
)

# Apollo mission photos are 1969–1972; exclude when user asks for modern/recent images.
_APOLLO_MISSIONS = frozenset({"Apollo 12", "Apollo 17"})
_MODERN_YEAR_CUTOFF = 2000


@lru_cache(maxsize=1)
def _clip_model():
    import torch
    from transformers import CLIPModel, CLIPProcessor

    device = settings.clip_device
    if device == "cuda" and not torch.cuda.is_available():
        device = "cpu"
    if device == "mps" and not torch.backends.mps.is_available():
        device = "cpu"

    model = CLIPModel.from_pretrained(settings.clip_model)
    processor = CLIPProcessor.from_pretrained(settings.clip_model)
    model.to(device)
    model.eval()
    return model, processor, device


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector))
    if norm <= 0:
        return vector
    return [x / norm for x in vector]


def _blend_vectors(a: list[float], b: list[float], *, weight_b: float = 0.45) -> list[float]:
    weight_a = 1.0 - weight_b
    blended = [weight_a * x + weight_b * y for x, y in zip(a, b)]
    return _normalize(blended)


def encode_text(query: str) -> list[float]:
    import torch

    model, processor, device = _clip_model()
    inputs = processor(text=[query], return_tensors="pt", padding=True, truncation=True)
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with torch.no_grad():
        features = model.get_text_features(**inputs)
        features = features / features.norm(dim=-1, keepdim=True)
    return features[0].cpu().tolist()


def encode_image(image_path: Path) -> list[float]:
    import torch
    from PIL import Image

    model, processor, device = _clip_model()
    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt")
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        features = features / features.norm(dim=-1, keepdim=True)
    return features[0].cpu().tolist()


def encode_asset(asset: ImageAsset) -> list[float]:
    """Fuse image + official description so text queries match metadata, not just pixels."""
    image_vec = encode_image(asset.stored_path)
    if not asset.caption:
        return image_vec
    text_vec = encode_text(asset.caption)
    return _blend_vectors(image_vec, text_vec)


def detect_query_shapes(query: str) -> set[str]:
    lower = query.lower()
    found: set[str] = set()
    for shape, terms in _QUERY_SHAPE_TERMS.items():
        if any(term in lower or term in query for term in terms):
            found.add(shape)
    return found


def detect_query_mission(query: str) -> str | None:
    lower = query.lower()
    for mission, terms in _MISSION_TERMS.items():
        if any(term in lower or term in query for term in terms):
            return mission
    return None


def detect_query_wants_modern(query: str) -> bool:
    """True when the user asks for recent/modern imagery (not Apollo-era photos)."""
    lower = query.lower()
    return any(term in lower or term in query for term in _MODERN_QUERY_TERMS)


def detect_query_years(query: str) -> set[int]:
    """Explicit calendar years mentioned in the query (e.g. 1996, 2023)."""
    return {int(m.group(0)) for m in _YEAR_RE.finditer(query)}


def _passes_year_filter(payload: dict[str, Any], query_years: set[int]) -> bool:
    if not query_years:
        return True
    year = payload.get("year")
    return isinstance(year, int) and year in query_years


def _passes_modern_filter(payload: dict[str, Any], wants_modern: bool) -> bool:
    if not wants_modern:
        return True
    mission = payload.get("mission")
    if mission in _APOLLO_MISSIONS:
        return False
    year = payload.get("year")
    if isinstance(year, int) and year < _MODERN_YEAR_CUTOFF:
        return False
    return True


def _rerank_score(
    payload: dict[str, Any],
    clip_score: float,
    *,
    wants_modern: bool,
    query_years: set[int] | None = None,
) -> float:
    """Composite rank: CLIP similarity + optional year/recency boost."""
    score = clip_score
    year = payload.get("year")
    if query_years and isinstance(year, int) and year in query_years:
        score += 0.15
    if wants_modern:
        if isinstance(year, int) and year >= _MODERN_YEAR_CUTOFF:
            score += 0.08 + (year - _MODERN_YEAR_CUTOFF) * 0.001
    return score


def _passes_shape_filter(payload: dict[str, Any], query_shapes: set[str]) -> bool:
    if not query_shapes:
        return True
    img_shapes = set(payload.get("shapes") or [])
    return bool(img_shapes & query_shapes)


def _passes_mission_filter(payload: dict[str, Any], query_mission: str | None) -> bool:
    if not query_mission:
        return True
    return payload.get("mission") == query_mission


def _passes_exclusion_filter(
    payload: dict[str, Any],
    exclude_missions: set[str] | None,
) -> bool:
    if not exclude_missions:
        return True
    mission = payload.get("mission")
    if mission and mission in exclude_missions:
        return False
    asset_url = str(payload.get("asset_url") or "").lower()
    if "apollo-12" in asset_url and "Apollo 12" in exclude_missions:
        return False
    if "apollo-17" in asset_url and "Apollo 17" in exclude_missions:
        return False
    return True


def _format_hit_text(payload: dict[str, Any]) -> str:
    title = payload.get("title_zh") or payload.get("title") or payload.get("source_doc") or "UAP image"
    desc = payload.get("description_zh") or payload.get("caption") or ""
    agency = payload.get("agency") or ""
    parts = [title]
    if agency:
        parts.append(f"来源: {agency}")
    if desc:
        parts.append(desc)
    return "\n\n".join(parts)


class ImageVectorStore:
    def __init__(self) -> None:
        self.collection = settings.qdrant_images_collection
        self.client = get_qdrant_client()

    def ensure_collection(self, vector_size: int = 512) -> None:
        if self.client.collection_exists(self.collection):
            return
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=qmodels.VectorParams(
                size=vector_size,
                distance=qmodels.Distance.COSINE,
            ),
        )

    def upsert_assets(self, assets: list[ImageAsset]) -> int:
        if not assets:
            return 0
        sample = encode_asset(assets[0])
        self.ensure_collection(len(sample))

        points = []
        for asset in assets:
            vector = encode_asset(asset)
            payload = {
                "asset_id": asset.asset_id,
                "asset_url": str(asset.stored_path.relative_to(settings.project_root)),
                "source_doc": asset.source_doc,
                "page": asset.page,
                "caption": asset.caption,
                "title": asset.title,
                "title_zh": asset.title_zh,
                "description_zh": asset.description_zh,
                "agency": asset.agency,
                "source_corpus": asset.source_corpus,
                "mission": asset.mission,
                "year": asset.year,
                "shapes": list(asset.shapes),
                "source_pdf": asset.source_pdf,
                "source_url": asset.source_url,
            }
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, asset.asset_id))
            points.append(
                qmodels.PointStruct(id=point_id, vector=vector, payload=payload)
            )
        self.client.upsert(collection_name=self.collection, points=points)
        return len(points)

    def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        exclude_missions: set[str] | list[str] | None = None,
    ) -> list[dict[str, Any]]:
        if not settings.multimodal_enabled:
            return []
        if not self.client.collection_exists(self.collection):
            return []

        k = top_k or settings.multimodal_top_k
        query_shapes = detect_query_shapes(query)
        query_mission = detect_query_mission(query)
        query_years = detect_query_years(query)
        wants_modern = detect_query_wants_modern(query)
        # Year/mission filters need a wide pool — CLIP alone may rank STS-80 low.
        excluded = set(exclude_missions or [])
        vector = encode_text(query)
        pool_size = max(k * 3, settings.multimodal_top_k * 3, 12)
        if query_years or query_mission or query_shapes:
            pool_size = max(pool_size, 64)
        response = self.client.query_points(
            collection_name=self.collection,
            query=vector,
            limit=pool_size,
            with_payload=True,
        )

        candidates: list[tuple[float, dict[str, Any]]] = []
        seen_asset_ids: set[str] = set()

        def _consider(score: float, payload: dict[str, Any]) -> None:
            asset_id = str(payload.get("asset_id") or "")
            if asset_id and asset_id in seen_asset_ids:
                return
            year_match = bool(query_years) and _passes_year_filter(payload, query_years)
            if score < settings.multimodal_min_score and not year_match:
                return
            if not _passes_shape_filter(payload, query_shapes):
                return
            if not _passes_mission_filter(payload, query_mission):
                return
            if not _passes_year_filter(payload, query_years):
                return
            if not _passes_exclusion_filter(payload, excluded):
                return
            if not _passes_modern_filter(payload, wants_modern):
                return
            rank_score = _rerank_score(
                payload,
                score,
                wants_modern=wants_modern,
                query_years=query_years,
            )
            if asset_id:
                seen_asset_ids.add(asset_id)
            candidates.append((rank_score, payload))

        for hit in response.points:
            _consider(float(hit.score), hit.payload or {})

        # Year/mission queries: scroll the whole collection so metadata matches
        # are not dropped when CLIP ranks them outside the ANN pool.
        if query_years or query_mission:
            offset = None
            while True:
                points, offset = self.client.scroll(
                    collection_name=self.collection,
                    limit=64,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                for point in points:
                    _consider(0.0, point.payload or {})
                if offset is None:
                    break

        candidates.sort(key=lambda item: item[0], reverse=True)

        results: list[dict[str, Any]] = []
        for rank_score, payload in candidates[:k]:
            agency = payload.get("agency") or ""
            title = payload.get("title") or payload.get("source_doc")
            hit_payload = {
                "score": rank_score,
                "text": _format_hit_text(payload),
                "source": f"{agency} · {title}" if agency else str(title),
                "page": payload.get("page"),
                "doc_id": payload.get("source_doc"),
                "corpus": "multimodal",
                "source_corpus": payload.get("source_corpus"),
                "asset_url": payload.get("asset_url"),
                "asset_id": payload.get("asset_id"),
                "agency": agency,
                "title": title,
                "title_zh": payload.get("title_zh"),
                "description_zh": payload.get("description_zh"),
                "mission": payload.get("mission"),
                "year": payload.get("year"),
                "shapes": payload.get("shapes") or [],
                "source_pdf": payload.get("source_pdf"),
                "source_url": payload.get("source_url"),
            }
            hit_payload["source_url"] = resolve_hit_source_url(hit_payload)
            results.append(hit_payload)
        return results

    def count(self) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        info = self.client.get_collection(self.collection)
        return info.points_count or 0


def multimodal_search(
    query: str,
    *,
    top_k: int | None = None,
    exclude_missions: set[str] | list[str] | None = None,
) -> list[dict[str, Any]]:
    return ImageVectorStore().search(
        query,
        top_k=top_k,
        exclude_missions=exclude_missions,
    )
