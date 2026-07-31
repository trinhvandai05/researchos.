from __future__ import annotations

import importlib.metadata
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from ..models import PageContent
from .base import ExtractionArtifact


_PAGE_SEPARATOR = re.compile(r"\n\s*(\d+)\s*\n-{20,}\s*\n", re.MULTILINE)


class MarkerCLIExtractor:
    name = "marker"

    def __init__(self, mode: str = "fast", disable_ocr: bool = True) -> None:
        if mode not in {"fast", "balanced"}:
            raise ValueError("Marker mode must be 'fast' or 'balanced'.")
        self.mode = mode
        self.disable_ocr = disable_ocr

    def is_available(self) -> bool:
        return shutil.which("marker_single") is not None

    def _build_command(self, pdf_path: Path, output_dir: Path) -> list[str]:
        command = [
            "marker_single",
            str(pdf_path),
            "--mode",
            self.mode,
            "--output_format",
            "markdown",
            "--output_dir",
            str(output_dir),
            "--paginate_output",
            "--disable_image_extraction",
        ]
        if self.disable_ocr:
            command.append("--disable_ocr")
        return command

    @staticmethod
    def _split_pages(markdown: str) -> list[PageContent]:
        matches = list(_PAGE_SEPARATOR.finditer(markdown))
        if not matches:
            return [PageContent(page_number=1, markdown=markdown)]

        pages: list[PageContent] = []
        preamble = markdown[: matches[0].start()].strip()
        for index, match in enumerate(matches):
            page_number = int(match.group(1))
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
            body = markdown[start:end].strip()
            if index == 0 and preamble:
                body = f"{preamble}\n\n{body}".strip()
            pages.append(PageContent(page_number=page_number, markdown=body))
        return pages

    def extract(self, pdf_path: Path) -> ExtractionArtifact:
        if not self.is_available():
            raise RuntimeError(
                "marker_single is not available. Install the optional fallback with: "
                "pip install marker-pdf==2.0.0"
            )

        with tempfile.TemporaryDirectory(prefix="researchos-marker-") as temp_dir:
            output_dir = Path(temp_dir)
            command = self._build_command(pdf_path, output_dir)
            started = time.perf_counter()
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
            )
            duration_ms = int((time.perf_counter() - started) * 1000)
            if completed.returncode != 0:
                stderr = completed.stderr.strip()[-4000:]
                stdout = completed.stdout.strip()[-2000:]
                raise RuntimeError(
                    f"Marker failed with exit code {completed.returncode}. "
                    f"stdout={stdout!r} stderr={stderr!r}"
                )

            candidates = sorted(output_dir.rglob("*.md"), key=lambda path: path.stat().st_mtime)
            if not candidates:
                raise RuntimeError("Marker finished successfully but produced no Markdown file.")
            markdown = candidates[-1].read_text(encoding="utf-8").strip() + "\n"
            pages = self._split_pages(markdown)

        try:
            version = importlib.metadata.version("marker-pdf")
        except importlib.metadata.PackageNotFoundError:
            version = None

        warnings: list[str] = []
        if self.disable_ocr:
            warnings.append(
                "Marker ran with --disable_ocr for a low-resource, text-layer-only fallback; "
                "equation recovery may be limited."
            )

        return ExtractionArtifact(
            pages=pages,
            markdown=markdown,
            extractor_name=self.name,
            extractor_version=version,
            duration_ms=duration_ms,
            raw_payload=None,
            command=command,
            warnings=warnings,
        )
