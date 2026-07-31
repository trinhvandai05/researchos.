from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from ..models import PageContent


@dataclass
class ExtractionArtifact:
    pages: list[PageContent]
    markdown: str
    extractor_name: str
    extractor_version: str | None
    duration_ms: int
    raw_payload: Any | None = None
    command: list[str] | None = None
    warnings: list[str] = field(default_factory=list)


class Extractor(Protocol):
    name: str

    def is_available(self) -> bool: ...

    def extract(self, pdf_path: Path) -> ExtractionArtifact: ...
