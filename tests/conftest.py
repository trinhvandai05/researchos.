from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "ResearchOS Phase 1", fontsize=18)
    page1.insert_textbox(
        pymupdf.Rect(72, 100, 520, 300),
        "This is a born-digital PDF with a usable text layer. " * 5,
        fontsize=11,
    )
    page2 = doc.new_page()
    page2.insert_text((72, 72), "Methods", fontsize=16)
    page2.insert_textbox(
        pymupdf.Rect(72, 100, 520, 300),
        "PyMuPDF4LLM preserves reading order, headings, and tables. " * 5,
        fontsize=11,
    )
    doc.save(path)
    doc.close()
    return path
