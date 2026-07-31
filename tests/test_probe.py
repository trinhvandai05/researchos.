from pathlib import Path

from researchos_pdf_phase1.models import ProbeMode
from researchos_pdf_phase1.probe import probe_pdf


def test_probe_digital_pdf(sample_pdf: Path) -> None:
    result = probe_pdf(sample_pdf)
    assert result.mode == ProbeMode.DIGITAL
    assert result.page_count == 2
    assert result.nonempty_page_ratio == 1.0
    assert result.average_chars_per_page > 100
    assert result.sha256
