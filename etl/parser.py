from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from config.settings import settings


@dataclass
class PageBlock:
    page: int | None
    text: str
    block_type: str = "text"  # text | table | header | footer | ...


@dataclass
class ParsedDocument:
    doc_id: str
    source: str
    corpus: str
    blocks: list[PageBlock] = field(default_factory=list)
    markdown_path: Path | None = None
    metadata: dict[str, str] = field(default_factory=dict)
    doc_type: str = "memo"


class MinerUParser:
    """Wrap MinerU CLI. P0 uses method=txt to skip OCR."""

    def __init__(
        self,
        method: str | None = None,
        backend: str | None = None,
        output_dir: Path | None = None,
    ):
        self.method = method or settings.mineru_method
        self.backend = backend or settings.mineru_backend
        self.output_dir = output_dir or settings.mineru_output_dir

    def is_available(self) -> bool:
        return shutil.which("mineru") is not None

    def parse(self, pdf_path: Path, corpus: str) -> ParsedDocument:
        pdf_path = pdf_path.resolve()
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        doc_id = pdf_path.stem
        doc_output = self.output_dir / doc_id
        doc_output.mkdir(parents=True, exist_ok=True)

        content_list_path = self._find_content_list(doc_output, doc_id)
        md_path = self._find_markdown_if_exists(doc_output, doc_id)
        if not content_list_path and not md_path:
            self._run_cli(pdf_path, doc_output)
            content_list_path = self._find_content_list(doc_output, doc_id)
            md_path = self._find_markdown(doc_output, doc_id)
        elif not md_path:
            md_path = self._find_markdown(doc_output, doc_id)

        blocks = (
            self._blocks_from_content_list(content_list_path)
            if content_list_path
            else self._blocks_from_markdown(md_path)
        )

        from etl.clean import prepare_document_text

        _, metadata, doc_type = prepare_document_text([b.text for b in blocks])

        return ParsedDocument(
            doc_id=doc_id,
            source=pdf_path.name,
            corpus=corpus,
            blocks=blocks,
            markdown_path=md_path,
            metadata=metadata,
            doc_type=doc_type,
        )

    def parse_from_mineru(
        self,
        doc_id: str,
        corpus: str,
        *,
        source: str | None = None,
    ) -> ParsedDocument:
        """Parse existing MinerU output without running CLI or requiring PDF on disk."""
        doc_output = self.output_dir / doc_id
        content_list_path = self._find_content_list(doc_output, doc_id)
        md_path = self._find_markdown_if_exists(doc_output, doc_id)
        if not content_list_path and not md_path:
            raise FileNotFoundError(
                f"MinerU 输出不存在: {doc_output}（需要 *_content_list.json 或 .md）"
            )
        if not md_path and content_list_path:
            md_path = content_list_path.with_suffix(".md")

        blocks = (
            self._blocks_from_content_list(content_list_path)
            if content_list_path
            else self._blocks_from_markdown(md_path)  # type: ignore[arg-type]
        )

        from etl.clean import prepare_document_text

        _, metadata, doc_type = prepare_document_text([b.text for b in blocks])

        return ParsedDocument(
            doc_id=doc_id,
            source=source or f"{doc_id}.pdf",
            corpus=corpus,
            blocks=blocks,
            markdown_path=md_path,
            metadata=metadata,
            doc_type=doc_type,
        )

    def _run_cli(self, pdf_path: Path, output_dir: Path) -> None:
        if not self.is_available():
            raise RuntimeError(
                "MinerU CLI 未安装。请执行: pip install 'mineru[core]' "
                "详见 README.md"
            )

        cmd = [
            "mineru",
            "-p",
            str(pdf_path),
            "-o",
            str(output_dir),
            "-m",
            self.method,
            "-b",
            self.backend,
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"MinerU 解析失败 ({pdf_path.name}):\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )

    def _find_markdown_if_exists(self, output_dir: Path, doc_id: str) -> Path | None:
        candidates = list(output_dir.rglob("*.md"))
        if not candidates:
            return None
        for path in candidates:
            if doc_id in path.stem:
                return path
        return candidates[0]

    def _find_markdown(self, output_dir: Path, doc_id: str) -> Path:
        path = self._find_markdown_if_exists(output_dir, doc_id)
        if path:
            return path
        raise FileNotFoundError(f"MinerU 未生成 Markdown: {output_dir}")

    def _find_content_list(self, output_dir: Path, doc_id: str) -> Path | None:
        candidates: list[Path] = []
        exact = f"{doc_id}_content_list.json"
        for path in output_dir.rglob(exact):
            candidates.append(path)
        if not candidates:
            for path in output_dir.rglob("*_content_list.json"):
                if path.name.endswith("_content_list_v2.json"):
                    continue
                candidates.append(path)
        if candidates:
            candidates.sort(key=lambda p: (doc_id not in p.name, len(str(p))))
            return candidates[0]
        for name in ("content_list.json", "middle.json"):
            matches = list(output_dir.rglob(name))
            if matches:
                return matches[0]
        return None

    def _blocks_from_content_list(self, json_path: Path) -> list[PageBlock]:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("pdf_info", raw.get("content", []))
        if not isinstance(items, list):
            return self._blocks_from_markdown(json_path.with_suffix(".md"))

        blocks: list[PageBlock] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            raw_type = str(item.get("type") or "text").lower()
            if raw_type == "image":
                continue
            text = (item.get("text") or item.get("content") or "").strip()
            if not text and raw_type == "table":
                text = str(
                    item.get("table_body")
                    or item.get("table_html")
                    or item.get("html")
                    or ""
                ).strip()
            if not text:
                continue
            page_idx = item.get("page_idx", item.get("page"))
            if isinstance(page_idx, int):
                page_num: int | None = page_idx + 1
            else:
                page_num = None
            block_type = "table" if raw_type == "table" else raw_type
            blocks.append(PageBlock(page=page_num, text=text, block_type=block_type))

        return blocks or [PageBlock(page=None, text="")]

    def _blocks_from_markdown(self, md_path: Path) -> list[PageBlock]:
        if not md_path.exists():
            return [PageBlock(page=None, text="")]
        text = md_path.read_text(encoding="utf-8")
        # Split on explicit page markers if MinerU inserted them
        parts = re.split(r"(?:^|\n)<!--\s*page\s*(\d+)\s*-->", text)
        if len(parts) > 1:
            blocks: list[PageBlock] = []
            if parts[0].strip():
                blocks.append(PageBlock(page=1, text=parts[0].strip()))
            for i in range(1, len(parts), 2):
                page = int(parts[i])
                body = parts[i + 1].strip() if i + 1 < len(parts) else ""
                if body:
                    blocks.append(PageBlock(page=page, text=body))
            return blocks

        from etl.nlp_chunker import split_markdown_into_blocks

        blocks = []
        for heading, section in split_markdown_into_blocks(text):
            block_text = f"## {heading}\n\n{section}".strip() if heading else section
            if block_text.strip():
                blocks.append(PageBlock(page=None, text=block_text.strip()))
        return blocks or [PageBlock(page=None, text=text)]
