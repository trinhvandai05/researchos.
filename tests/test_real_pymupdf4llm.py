from pathlib import Path

import pytest

from researchos_pdf_phase1.extractors.pymupdf4llm_extractor import PyMuPDF4LLMExtractor
from researchos_pdf_phase1.models import QualityStatus
from researchos_pdf_phase1.probe import probe_pdf
from researchos_pdf_phase1.quality import assess_quality


def test_real_pymupdf4llm_extraction(sample_pdf: Path) -> None:
    pytest.importorskip("pymupdf4llm")
    artifact = PyMuPDF4LLMExtractor().extract(sample_pdf)
    quality = assess_quality(probe_pdf(sample_pdf), artifact.pages)
    assert len(artifact.pages) == 2
    assert "ResearchOS" in artifact.markdown
    assert quality.status == QualityStatus.PASSED
