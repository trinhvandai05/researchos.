from pathlib import Path

from researchos_pdf_phase1.models import PageContent, QualityStatus
from researchos_pdf_phase1.probe import probe_pdf
from researchos_pdf_phase1.quality import assess_quality


def test_quality_passes_clean_output(sample_pdf: Path) -> None:
    probe = probe_pdf(sample_pdf)
    pages = [
        PageContent(page_number=1, markdown="# ResearchOS\n\n" + "Clean content. " * 20),
        PageContent(page_number=2, markdown="## Methods\n\n" + "More content. " * 20),
    ]
    quality = assess_quality(probe, pages)
    assert quality.status == QualityStatus.PASSED
    assert quality.page_count_match
    assert quality.score >= 0.8


def test_quality_rejects_page_count_mismatch(sample_pdf: Path) -> None:
    probe = probe_pdf(sample_pdf)
    quality = assess_quality(probe, [PageContent(page_number=1, markdown="content")])
    assert quality.status == QualityStatus.FAILED
    assert not quality.page_count_match
