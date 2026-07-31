from __future__ import annotations

import re
from collections import Counter

from .config import QualityThresholds
from .models import DocumentProbe, PageContent, QualityMetrics, QualityStatus


def _ratio(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else 0.0


def _repeated_line_ratio(pages: list[PageContent]) -> float:
    all_lines: list[str] = []
    per_page_lines: list[set[str]] = []
    for page in pages:
        normalized = {
            re.sub(r"\s+", " ", line).strip().casefold()
            for line in page.markdown.splitlines()
            if 3 <= len(line.strip()) <= 180
        }
        per_page_lines.append(normalized)
        all_lines.extend(normalized)

    if not all_lines or len(pages) < 2:
        return 0.0

    occurrence_by_page = Counter(line for lines in per_page_lines for line in lines)
    repeated = {line for line, count in occurrence_by_page.items() if count >= 2}
    repeated_occurrences = sum(1 for line in all_lines if line in repeated)
    return _ratio(repeated_occurrences, len(all_lines))


def assess_quality(
    probe: DocumentProbe,
    pages: list[PageContent],
    thresholds: QualityThresholds | None = None,
) -> QualityMetrics:
    thresholds = thresholds or QualityThresholds()
    text = "\n".join(page.markdown for page in pages)
    output_page_count = len(pages)
    page_count_match = output_page_count == probe.page_count
    nonempty_pages = [page for page in pages if len(page.markdown.strip()) >= 20]
    nonempty_ratio = _ratio(len(nonempty_pages), max(probe.page_count, 1))
    average_chars = _ratio(sum(len(page.markdown.strip()) for page in nonempty_pages), len(nonempty_pages))
    replacement_ratio = _ratio(text.count("\ufffd"), len(text))
    repeated_ratio = _repeated_line_ratio(pages)

    warnings: list[str] = []
    hard_failures: list[str] = []

    if probe.page_count <= 0:
        hard_failures.append("Source PDF has no pages.")
    if not page_count_match:
        hard_failures.append(
            f"Page count mismatch: source={probe.page_count}, output={output_page_count}."
        )
    if not text.strip():
        hard_failures.append("Extractor returned empty text.")
    if nonempty_ratio < thresholds.min_nonempty_page_ratio:
        warnings.append(
            f"Non-empty page ratio {nonempty_ratio:.3f} is below "
            f"{thresholds.min_nonempty_page_ratio:.3f}."
        )
    if average_chars < thresholds.min_average_chars_per_nonempty_page:
        warnings.append(
            f"Average chars/non-empty page {average_chars:.1f} is below "
            f"{thresholds.min_average_chars_per_nonempty_page:.1f}."
        )
    if replacement_ratio > thresholds.max_replacement_char_ratio:
        warnings.append(
            f"Replacement-character ratio {replacement_ratio:.4f} exceeds "
            f"{thresholds.max_replacement_char_ratio:.4f}."
        )
    if repeated_ratio > thresholds.max_repeated_line_ratio:
        warnings.append(
            f"Repeated-line ratio {repeated_ratio:.3f} exceeds "
            f"{thresholds.max_repeated_line_ratio:.3f}; headers/footers may remain."
        )

    score = 1.0
    if not page_count_match:
        score -= 0.45
    score -= min(max(thresholds.min_nonempty_page_ratio - nonempty_ratio, 0.0) * 1.2, 0.35)
    if average_chars < thresholds.min_average_chars_per_nonempty_page:
        score -= 0.15
    if replacement_ratio > thresholds.max_replacement_char_ratio:
        score -= min(0.25, replacement_ratio * 5)
    if repeated_ratio > thresholds.max_repeated_line_ratio:
        score -= min(0.15, repeated_ratio - thresholds.max_repeated_line_ratio)
    score = min(max(score, 0.0), 1.0)

    if hard_failures:
        status = QualityStatus.FAILED
    elif score >= thresholds.pass_score and not warnings:
        status = QualityStatus.PASSED
    elif score >= 0.55:
        status = QualityStatus.NEEDS_FALLBACK
    else:
        status = QualityStatus.FAILED

    return QualityMetrics(
        status=status,
        score=score,
        page_count_match=page_count_match,
        output_page_count=output_page_count,
        nonempty_page_ratio=min(max(nonempty_ratio, 0.0), 1.0),
        average_chars_per_nonempty_page=max(average_chars, 0.0),
        replacement_char_ratio=min(max(replacement_ratio, 0.0), 1.0),
        repeated_line_ratio=min(max(repeated_ratio, 0.0), 1.0),
        warnings=warnings,
        hard_failures=hard_failures,
    )
