from __future__ import annotations

import math
import string
from pathlib import Path
from typing import Iterable

import pymupdf

from .io_utils import sha256_file
from .models import DocumentProbe, PageProbe, ProbeMode


def _safe_ratio(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else 0.0


def _printable_ratio(text: str) -> float:
    if not text:
        return 0.0
    printable = sum(1 for char in text if char.isprintable() or char in "\n\t")
    return _safe_ratio(printable, len(text))


def _replacement_ratio(text: str) -> float:
    return _safe_ratio(text.count("\ufffd"), len(text))


def _image_area_ratio(page: pymupdf.Page) -> tuple[int, float]:
    page_area = max(float(page.rect.width * page.rect.height), 1.0)
    image_rects: list[pymupdf.Rect] = []
    seen: set[tuple[float, float, float, float]] = set()
    for image in page.get_images(full=True):
        xref = image[0]
        try:
            rects = page.get_image_rects(xref)
        except Exception:
            rects = []
        for rect in rects:
            key = tuple(round(value, 2) for value in (rect.x0, rect.y0, rect.x1, rect.y1))
            if key not in seen:
                seen.add(key)
                image_rects.append(rect)
    covered = min(sum(max(float(rect.width * rect.height), 0.0) for rect in image_rects), page_area)
    return len(image_rects), _safe_ratio(covered, page_area)


def _likely_multicolumn(blocks: Iterable[tuple], page_width: float) -> bool:
    candidates: list[tuple[float, float, float, float]] = []
    for block in blocks:
        if len(block) < 7 or block[6] != 0:
            continue
        x0, y0, x1, y1 = map(float, block[:4])
        if x1 <= x0 or y1 <= y0:
            continue
        if (x1 - x0) < page_width * 0.15:
            continue
        candidates.append((x0, y0, x1, y1))

    if len(candidates) < 4:
        return False

    left = [block for block in candidates if block[2] <= page_width * 0.58]
    right = [block for block in candidates if block[0] >= page_width * 0.42]
    if len(left) < 2 or len(right) < 2:
        return False

    left_y = (min(item[1] for item in left), max(item[3] for item in left))
    right_y = (min(item[1] for item in right), max(item[3] for item in right))
    overlap = max(0.0, min(left_y[1], right_y[1]) - max(left_y[0], right_y[0]))
    span = max(left_y[1], right_y[1]) - min(left_y[0], right_y[0])
    return _safe_ratio(overlap, span) >= 0.25


def probe_pdf(path: Path) -> DocumentProbe:
    path = path.resolve()
    digest = sha256_file(path)
    warnings: list[str] = []

    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        return DocumentProbe(
            source_path=str(path),
            sha256=digest,
            file_size_bytes=path.stat().st_size,
            page_count=0,
            mode=ProbeMode.INVALID,
            pages=[],
            nonempty_page_ratio=0.0,
            average_chars_per_page=0.0,
            multicolumn_page_ratio=0.0,
            average_image_area_ratio=0.0,
            warnings=[f"Cannot open PDF: {exc}"],
        )

    with doc:
        if doc.needs_pass or doc.is_encrypted:
            return DocumentProbe(
                source_path=str(path),
                sha256=digest,
                file_size_bytes=path.stat().st_size,
                page_count=doc.page_count,
                mode=ProbeMode.ENCRYPTED,
                metadata=doc.metadata or {},
                pages=[],
                nonempty_page_ratio=0.0,
                average_chars_per_page=0.0,
                multicolumn_page_ratio=0.0,
                average_image_area_ratio=0.0,
                warnings=["Password-protected PDF is not supported in Phase 1."],
            )

        page_results: list[PageProbe] = []
        for index, page in enumerate(doc):
            text = page.get_text("text") or ""
            words = page.get_text("words") or []
            blocks = page.get_text("blocks") or []
            image_count, image_ratio = _image_area_ratio(page)
            try:
                drawing_count = len(page.get_drawings())
            except Exception:
                drawing_count = 0

            page_results.append(
                PageProbe(
                    page_number=index + 1,
                    char_count=len(text.strip()),
                    word_count=len(words),
                    text_block_count=sum(1 for block in blocks if len(block) >= 7 and block[6] == 0),
                    image_count=image_count,
                    drawing_count=drawing_count,
                    image_area_ratio=min(max(image_ratio, 0.0), 1.0),
                    printable_char_ratio=min(max(_printable_ratio(text), 0.0), 1.0),
                    replacement_char_ratio=min(max(_replacement_ratio(text), 0.0), 1.0),
                    likely_multicolumn=_likely_multicolumn(blocks, float(page.rect.width)),
                )
            )

        page_count = doc.page_count
        nonempty = sum(page.char_count >= 20 for page in page_results)
        nonempty_ratio = _safe_ratio(nonempty, page_count)
        avg_chars = _safe_ratio(sum(page.char_count for page in page_results), page_count)
        multicolumn_ratio = _safe_ratio(sum(page.likely_multicolumn for page in page_results), page_count)
        avg_image_ratio = _safe_ratio(sum(page.image_area_ratio for page in page_results), page_count)

        if page_count == 0:
            mode = ProbeMode.INVALID
            warnings.append("PDF has zero pages.")
        elif nonempty_ratio >= 0.90:
            mode = ProbeMode.DIGITAL
        elif nonempty_ratio >= 0.25:
            mode = ProbeMode.MIXED
            warnings.append("Some pages have little or no extractable text.")
        else:
            mode = ProbeMode.IMAGE_ONLY
            warnings.append("Most pages have no usable text layer.")

        high_replacement_pages = [p.page_number for p in page_results if p.replacement_char_ratio > 0.01]
        if high_replacement_pages:
            warnings.append(f"Garbled characters detected on pages: {high_replacement_pages[:20]}")

        likely_complex = (
            multicolumn_ratio >= 0.15
            or avg_image_ratio >= 0.35
            or any(page.drawing_count >= 250 for page in page_results)
        )

        metadata = {key: value for key, value in (doc.metadata or {}).items() if value not in (None, "")}

    return DocumentProbe(
        source_path=str(path),
        sha256=digest,
        file_size_bytes=path.stat().st_size,
        page_count=page_count,
        mode=mode,
        metadata=metadata,
        pages=page_results,
        nonempty_page_ratio=min(max(nonempty_ratio, 0.0), 1.0),
        average_chars_per_page=max(avg_chars, 0.0),
        multicolumn_page_ratio=min(max(multicolumn_ratio, 0.0), 1.0),
        average_image_area_ratio=min(max(avg_image_ratio, 0.0), 1.0),
        likely_complex_layout=likely_complex,
        warnings=warnings,
    )
