from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class FallbackPolicy(StrEnum):
    AUTO = "auto"
    NEVER = "never"
    ALWAYS = "always"


@dataclass(frozen=True)
class QualityThresholds:
    min_nonempty_page_ratio: float = 0.90
    min_average_chars_per_nonempty_page: float = 40.0
    max_replacement_char_ratio: float = 0.005
    max_repeated_line_ratio: float = 0.45
    pass_score: float = 0.80


@dataclass(frozen=True)
class PipelineOptions:
    recursive: bool = True
    write_markdown: bool = True
    resume: bool = True
    fallback_policy: FallbackPolicy = FallbackPolicy.AUTO
    marker_mode: str = "fast"
    marker_disable_ocr: bool = True
    max_files: int | None = None
