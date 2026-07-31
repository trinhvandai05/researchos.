from __future__ import annotations

from pathlib import Path

from researchos_pdf_phase1.config import FallbackPolicy, PipelineOptions
from researchos_pdf_phase1.extractors.base import ExtractionArtifact
from researchos_pdf_phase1.models import EntryStatus, PageContent
from researchos_pdf_phase1.pipeline import PipelineRunner
from researchos_pdf_phase1.validation import validate_corpus


class FakeExtractor:
    name = "fake-primary"

    def is_available(self) -> bool:
        return True

    def extract(self, pdf_path: Path) -> ExtractionArtifact:
        pages = [
            PageContent(page_number=1, markdown="# Title\n\n" + "Body text. " * 30),
            PageContent(page_number=2, markdown="## Methods\n\n" + "Method text. " * 30),
        ]
        return ExtractionArtifact(
            pages=pages,
            markdown="\n\n".join(page.markdown for page in pages),
            extractor_name=self.name,
            extractor_version="test",
            duration_ms=1,
            raw_payload={"source": "fake"},
        )


class UnavailableFallback:
    name = "unavailable"

    def is_available(self) -> bool:
        return False

    def extract(self, pdf_path: Path) -> ExtractionArtifact:
        raise AssertionError("Must not be called")


def test_pipeline_writes_canonical_corpus(sample_pdf: Path, tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    input_dir.mkdir()
    target = input_dir / sample_pdf.name
    target.write_bytes(sample_pdf.read_bytes())
    duplicate = input_dir / "duplicate.pdf"
    duplicate.write_bytes(sample_pdf.read_bytes())

    runner = PipelineRunner(
        options=PipelineOptions(fallback_policy=FallbackPolicy.NEVER),
        primary_extractor=FakeExtractor(),
        fallback_extractor=UnavailableFallback(),
    )
    manifest = runner.run(input_dir, output_dir)

    assert manifest.summary[EntryStatus.SUCCESS.value] == 1
    assert manifest.summary[EntryStatus.DUPLICATE.value] == 1
    assert (output_dir / "manifest.json").exists()
    assert len(list((output_dir / "documents").glob("*.json"))) == 1
    valid, errors = validate_corpus(output_dir)
    assert valid, errors


class FailingExtractor:
    name = "failing"

    def is_available(self) -> bool:
        return True

    def extract(self, pdf_path: Path) -> ExtractionArtifact:
        raise RuntimeError("primary boom")


class GoodFallback(FakeExtractor):
    name = "good-fallback"


def test_pipeline_uses_fallback_when_primary_raises(sample_pdf: Path, tmp_path: Path) -> None:
    input_dir = tmp_path / "input_fallback"
    output_dir = tmp_path / "output_fallback"
    input_dir.mkdir()
    (input_dir / "sample.pdf").write_bytes(sample_pdf.read_bytes())

    runner = PipelineRunner(
        options=PipelineOptions(fallback_policy=FallbackPolicy.AUTO),
        primary_extractor=FailingExtractor(),
        fallback_extractor=GoodFallback(),
    )
    manifest = runner.run(input_dir, output_dir)

    assert manifest.summary[EntryStatus.SUCCESS.value] == 1
    entry = manifest.entries[0]
    assert entry.extractor == "good-fallback"
