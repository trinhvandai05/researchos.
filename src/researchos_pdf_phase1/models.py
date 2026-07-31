from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ProbeMode(StrEnum):
    DIGITAL = "digital"
    MIXED = "mixed"
    IMAGE_ONLY = "image_only"
    ENCRYPTED = "encrypted"
    INVALID = "invalid"


class QualityStatus(StrEnum):
    PASSED = "passed"
    NEEDS_FALLBACK = "needs_fallback"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class EntryStatus(StrEnum):
    SUCCESS = "success"
    NEEDS_REVIEW = "needs_review"
    DUPLICATE = "duplicate"
    SKIPPED = "skipped"
    FAILED = "failed"


class PageProbe(BaseModel):
    page_number: int = Field(ge=1)
    char_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    text_block_count: int = Field(ge=0)
    image_count: int = Field(ge=0)
    drawing_count: int = Field(ge=0)
    image_area_ratio: float = Field(ge=0, le=1)
    printable_char_ratio: float = Field(ge=0, le=1)
    replacement_char_ratio: float = Field(ge=0, le=1)
    likely_multicolumn: bool = False


class DocumentProbe(BaseModel):
    source_path: str
    sha256: str
    file_size_bytes: int = Field(ge=0)
    page_count: int = Field(ge=0)
    mode: ProbeMode
    metadata: dict[str, Any] = Field(default_factory=dict)
    pages: list[PageProbe] = Field(default_factory=list)
    nonempty_page_ratio: float = Field(ge=0, le=1)
    average_chars_per_page: float = Field(ge=0)
    multicolumn_page_ratio: float = Field(ge=0, le=1)
    average_image_area_ratio: float = Field(ge=0, le=1)
    likely_complex_layout: bool = False
    warnings: list[str] = Field(default_factory=list)


class ExtractorInfo(BaseModel):
    name: str
    version: str | None = None
    fallback_used: bool = False
    duration_ms: int = Field(ge=0)
    command: list[str] | None = None


class PageContent(BaseModel):
    page_number: int = Field(ge=1)
    markdown: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    toc_items: list[Any] = Field(default_factory=list)
    page_boxes: list[dict[str, Any]] = Field(default_factory=list)


class QualityMetrics(BaseModel):
    status: QualityStatus
    score: float = Field(ge=0, le=1)
    page_count_match: bool
    output_page_count: int = Field(ge=0)
    nonempty_page_ratio: float = Field(ge=0, le=1)
    average_chars_per_nonempty_page: float = Field(ge=0)
    replacement_char_ratio: float = Field(ge=0, le=1)
    repeated_line_ratio: float = Field(ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)
    hard_failures: list[str] = Field(default_factory=list)


class CanonicalDocument(BaseModel):
    schema_version: str = "1.0"
    document_id: str
    source_path: str
    source_filename: str
    sha256: str
    file_size_bytes: int = Field(ge=0)
    page_count: int = Field(ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    probe: DocumentProbe
    extractor: ExtractorInfo
    quality: QualityMetrics
    pages: list[PageContent]
    markdown: str
    raw_extractor_payload: Any | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ManifestEntry(BaseModel):
    source_path: str
    source_filename: str
    sha256: str | None = None
    document_id: str | None = None
    status: EntryStatus
    extractor: str | None = None
    quality_status: QualityStatus | None = None
    output_json: str | None = None
    output_markdown: str | None = None
    duplicate_of: str | None = None
    error: str | None = None
    warnings: list[str] = Field(default_factory=list)


class CorpusManifest(BaseModel):
    schema_version: str = "1.0"
    corpus_id: str
    input_dir: str
    output_dir: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    recursive: bool
    fallback_policy: str
    entries: list[ManifestEntry] = Field(default_factory=list)

    @property
    def summary(self) -> dict[str, int]:
        counts = {status.value: 0 for status in EntryStatus}
        for entry in self.entries:
            counts[entry.status.value] += 1
        return counts
