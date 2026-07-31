from __future__ import annotations

import importlib.metadata
import json
import time
from pathlib import Path
from typing import Any

from ..models import PageContent
from .base import ExtractionArtifact


class PyMuPDF4LLMExtractor:
    name = "pymupdf4llm"

    def is_available(self) -> bool:
        try:
            import pymupdf4llm  # noqa: F401
        except ImportError:
            return False
        return True

    def extract(self, pdf_path: Path) -> ExtractionArtifact:
        try:
            import pymupdf4llm
        except ImportError as exc:
            raise RuntimeError(
                "pymupdf4llm is not installed. Run: pip install pymupdf4llm==1.28.0"
            ) from exc

        started = time.perf_counter()
        chunks = pymupdf4llm.to_markdown(
            str(pdf_path),
            page_chunks=True,
            use_ocr=False,
            write_images=False,
            embed_images=False,
            show_progress=False,
        )
        raw_json = pymupdf4llm.to_json(
            str(pdf_path),
            use_ocr=False,
            write_images=False,
            embed_images=False,
            show_progress=False,
        )
        duration_ms = int((time.perf_counter() - started) * 1000)

        if not isinstance(chunks, list):
            chunks = [{"metadata": {"page_number": 1}, "text": str(chunks)}]

        pages: list[PageContent] = []
        for index, chunk in enumerate(chunks):
            metadata = dict(chunk.get("metadata") or {})
            page_number = int(metadata.get("page_number") or index + 1)
            page_boxes = [dict(item) for item in (chunk.get("page_boxes") or [])]
            pages.append(
                PageContent(
                    page_number=page_number,
                    markdown=str(chunk.get("text") or ""),
                    metadata=metadata,
                    toc_items=list(chunk.get("toc_items") or []),
                    page_boxes=page_boxes,
                )
            )

        pages.sort(key=lambda page: page.page_number)
        markdown = "\n\n".join(page.markdown.rstrip() for page in pages).strip() + "\n"

        try:
            raw_payload: Any = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
        except json.JSONDecodeError:
            raw_payload = {"unparsed_json": raw_json}

        try:
            version = importlib.metadata.version("pymupdf4llm")
        except importlib.metadata.PackageNotFoundError:
            version = getattr(pymupdf4llm, "version", None)

        return ExtractionArtifact(
            pages=pages,
            markdown=markdown,
            extractor_name=self.name,
            extractor_version=str(version) if version else None,
            duration_ms=duration_ms,
            raw_payload=raw_payload,
        )
