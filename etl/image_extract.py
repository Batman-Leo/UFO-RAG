from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from config.settings import settings


@dataclass
class ImageAsset:
    asset_id: str
    source_path: Path
    stored_path: Path
    source_doc: str
    page: int | None
    caption: str
    title: str = ""
    agency: str = ""
    source_corpus: str = "declassified"
    mission: str | None = None
    year: int | None = None
    shapes: tuple[str, ...] = ()
    title_zh: str = ""
    description_zh: str = ""
    source_pdf: str | None = None
    source_url: str | None = None


def _parse_page(item: dict) -> int | None:
    for key in ("page_idx", "page", "page_num"):
        val = item.get(key)
        if isinstance(val, int):
            return val
    return None


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}


def _load_image_manifest(folder: Path) -> dict[str, dict]:
    manifest_path = folder / "manifest.json"
    if not manifest_path.is_file():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def discover_folder_images(
    folder: Path,
    *,
    source_doc: str | None = None,
) -> list[ImageAsset]:
    """Scan a directory of standalone image files (e.g. data/raw/declassified/images)."""
    assets: list[ImageAsset] = []
    if not folder.is_dir():
        return assets

    manifest = _load_image_manifest(folder)
    seen: set[str] = set()
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        resolved = str(path.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)

        meta = manifest.get(path.name, {})
        stem = path.stem
        doc = source_doc or meta.get("source_doc") or meta.get("mission") or stem
        caption = meta.get("description") or stem.replace("-", " ").replace("_", " ")
        shapes_raw = meta.get("shapes") or []
        shapes = tuple(str(s).lower() for s in shapes_raw if s)
        asset_id = uuid.uuid5(uuid.NAMESPACE_URL, resolved).hex[:16]
        assets.append(
            ImageAsset(
                asset_id=asset_id,
                source_path=path,
                stored_path=settings.assets_images_dir / f"{asset_id}{path.suffix.lower()}",
                source_doc=doc,
                page=None,
                caption=caption,
                title=meta.get("title") or stem,
                agency=meta.get("agency") or "",
                source_corpus=meta.get("source_corpus") or "declassified",
                mission=meta.get("mission"),
                year=meta.get("year"),
                shapes=shapes,
                title_zh=meta.get("title_zh") or "",
                description_zh=meta.get("description_zh") or "",
                source_pdf=meta.get("source_pdf"),
                source_url=meta.get("source_url"),
            )
        )
    return assets


def discover_mineru_images(mineru_root: Path | None = None) -> list[ImageAsset]:
    """Scan MinerU content_list JSON for embedded images."""
    root = mineru_root or settings.mineru_output_dir
    assets: list[ImageAsset] = []
    if not root.exists():
        return assets

    seen: set[str] = set()
    for json_path in sorted(root.rglob("*content_list.json")):
        try:
            items = json.loads(json_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(items, list):
            continue

        doc_id = json_path.parent.parent.name
        if doc_id == "auto" or doc_id == "txt":
            doc_id = json_path.parent.parent.parent.name

        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("type") != "image":
                continue
            img = item.get("img_path") or item.get("image_path")
            if not img and isinstance(item.get("image_source"), dict):
                img = item["image_source"].get("path")
            if not img:
                continue

            src = (json_path.parent / str(img)).resolve()
            if not src.exists() or str(src) in seen:
                continue
            seen.add(str(src))

            caption_parts: list[str] = []
            for key in ("img_caption", "image_caption", "caption"):
                val = item.get(key)
                if isinstance(val, list):
                    caption_parts.extend(str(v) for v in val if v)
                elif val:
                    caption_parts.append(str(val))

            asset_id = uuid.uuid5(uuid.NAMESPACE_URL, str(src)).hex[:16]
            assets.append(
                ImageAsset(
                    asset_id=asset_id,
                    source_path=src,
                    stored_path=settings.assets_images_dir / f"{asset_id}{src.suffix.lower()}",
                    source_doc=doc_id,
                    page=_parse_page(item),
                    caption=" ".join(caption_parts).strip(),
                )
            )
    return assets


def copy_assets(assets: list[ImageAsset]) -> list[ImageAsset]:
    settings.assets_images_dir.mkdir(parents=True, exist_ok=True)
    copied: list[ImageAsset] = []
    for asset in assets:
        if not asset.source_path.exists():
            continue
        if not asset.stored_path.exists():
            shutil.copy2(asset.source_path, asset.stored_path)
        copied.append(asset)
    return copied


def extract_from_pdf_pymupdf(pdf_path: Path) -> list[ImageAsset]:
    """Fallback: extract raster images directly from PDF."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return []

    assets: list[ImageAsset] = []
    doc_id = pdf_path.stem
    settings.assets_images_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf_path)
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        for img_index, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base = doc.extract_image(xref)
            ext = base.get("ext", "png")
            asset_id = uuid.uuid5(
                uuid.NAMESPACE_URL, f"{pdf_path}:{page_idx}:{img_index}"
            ).hex[:16]
            stored = settings.assets_images_dir / f"{asset_id}.{ext}"
            if not stored.exists():
                stored.write_bytes(base["image"])
            assets.append(
                ImageAsset(
                    asset_id=asset_id,
                    source_path=stored,
                    stored_path=stored,
                    source_doc=doc_id,
                    page=page_idx + 1,
                    caption="",
                )
            )
    doc.close()
    return assets
