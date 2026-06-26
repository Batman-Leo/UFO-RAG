#!/usr/bin/env python3
"""Extract images from MinerU output / PDFs and ingest into CLIP vector store."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402
from etl.image_extract import (  # noqa: E402
    copy_assets,
    discover_folder_images,
    discover_mineru_images,
    extract_from_pdf_pymupdf,
)
from retrieval.multimodal import ImageVectorStore  # noqa: E402

console = Console()


def main() -> None:
    parser = argparse.ArgumentParser(description="UFO RAG — 图片 CLIP 入库 (P3)")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(settings.data_raw_dir / "declassified" / "images"),
        help="图片目录、MinerU 输出目录或 PDF 文件（默认 data/raw/declassified/images）",
    )
    args = parser.parse_args()
    target = Path(args.path)

    assets: list = []
    if target.is_file() and target.suffix.lower() == ".pdf":
        assets = extract_from_pdf_pymupdf(target)
    elif target.is_dir():
        assets = discover_folder_images(target)
        if not assets:
            assets = discover_mineru_images(target)
    else:
        console.print(f"[red]路径无效: {target}[/]")
        sys.exit(1)

    if not assets:
        console.print("[yellow]未发现可入库图片。[/]")
        return

    assets = copy_assets(assets)
    console.print(f"[bold]发现[/] {len(assets)} 张图片，开始 CLIP 编码…")

    store = ImageVectorStore()
    count = store.upsert_assets(assets)
    console.print(f"[green]完成[/] {count} 张图片 → Qdrant `{settings.qdrant_images_collection}`")


if __name__ == "__main__":
    main()
