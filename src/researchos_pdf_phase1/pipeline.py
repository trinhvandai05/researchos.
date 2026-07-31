from __future__ import annotations

import traceback
import uuid
from pathlib import Path

from .config import FallbackPolicy, PipelineOptions, QualityThresholds
from .discovery import discover_pdfs
from .extractors import Extractor, MarkerCLIExtractor, PyMuPDF4LLMExtractor
from .io_utils import atomic_write_json, atomic_write_text, read_json, sha256_file
from .models import (
    CanonicalDocument,
    CorpusManifest,
    EntryStatus,
    ExtractorInfo,
    ManifestEntry,
    ProbeMode,
    QualityStatus,
)
from .probe import probe_pdf
from .quality import assess_quality


class PipelineRunner:
    def __init__(
        self,
        options: PipelineOptions | None = None,
        thresholds: QualityThresholds | None = None,
        primary_extractor: Extractor | None = None,
        fallback_extractor: Extractor | None = None,
    ) -> None:
        self.options = options or PipelineOptions()
        self.thresholds = thresholds or QualityThresholds()
        self.primary = primary_extractor or PyMuPDF4LLMExtractor()
        self.fallback = fallback_extractor or MarkerCLIExtractor(
            mode=self.options.marker_mode,
            disable_ocr=self.options.marker_disable_ocr,
        )

    def _should_fallback(self, quality_status: QualityStatus) -> bool:
        policy = self.options.fallback_policy
        if policy == FallbackPolicy.NEVER:
            return False
        if policy == FallbackPolicy.ALWAYS:
            return True
        return quality_status in {QualityStatus.NEEDS_FALLBACK, QualityStatus.FAILED}

    @staticmethod
    def _load_existing(path: Path) -> CanonicalDocument | None:
        try:
            return CanonicalDocument.model_validate(read_json(path))
        except Exception:
            return None

    def run(self, input_dir: Path, output_dir: Path) -> CorpusManifest:
        input_dir = input_dir.resolve()
        output_dir = output_dir.resolve()
        documents_dir = output_dir / "documents"
        markdown_dir = output_dir / "markdown"
        documents_dir.mkdir(parents=True, exist_ok=True)
        if self.options.write_markdown:
            markdown_dir.mkdir(parents=True, exist_ok=True)

        pdfs = discover_pdfs(input_dir, recursive=self.options.recursive)
        if self.options.max_files is not None:
            pdfs = pdfs[: self.options.max_files]

        manifest = CorpusManifest(
            corpus_id=str(uuid.uuid4()),
            input_dir=str(input_dir),
            output_dir=str(output_dir),
            recursive=self.options.recursive,
            fallback_policy=self.options.fallback_policy.value,
        )
        seen: dict[str, str] = {}

        for pdf_path in pdfs:
            relative_source = str(pdf_path.relative_to(input_dir))
            try:
                digest = sha256_file(pdf_path)
                if digest in seen:
                    manifest.entries.append(
                        ManifestEntry(
                            source_path=relative_source,
                            source_filename=pdf_path.name,
                            sha256=digest,
                            document_id=digest,
                            status=EntryStatus.DUPLICATE,
                            duplicate_of=seen[digest],
                        )
                    )
                    continue
                seen[digest] = relative_source

                json_path = documents_dir / f"{digest}.json"
                markdown_path = markdown_dir / f"{digest}.md"
                if self.options.resume and json_path.exists():
                    existing = self._load_existing(json_path)
                    if existing and existing.sha256 == digest:
                        manifest.entries.append(
                            ManifestEntry(
                                source_path=relative_source,
                                source_filename=pdf_path.name,
                                sha256=digest,
                                document_id=digest,
                                status=EntryStatus.SKIPPED,
                                extractor=existing.extractor.name,
                                quality_status=existing.quality.status,
                                output_json=str(json_path.relative_to(output_dir)),
                                output_markdown=(
                                    str(markdown_path.relative_to(output_dir))
                                    if markdown_path.exists()
                                    else None
                                ),
                                warnings=["Existing valid output reused because --resume is enabled."],
                            )
                        )
                        continue

                probe = probe_pdf(pdf_path)
                if probe.mode in {ProbeMode.INVALID, ProbeMode.ENCRYPTED}:
                    raise RuntimeError("; ".join(probe.warnings) or f"Unsupported PDF mode: {probe.mode}")

                primary_artifact = None
                primary_quality = None
                primary_error: Exception | None = None
                pipeline_warnings = list(probe.warnings)
                try:
                    primary_artifact = self.primary.extract(pdf_path)
                    primary_quality = assess_quality(
                        probe, primary_artifact.pages, self.thresholds
                    )
                    pipeline_warnings.extend(primary_artifact.warnings)
                except Exception as exc:
                    primary_error = exc
                    pipeline_warnings.append(f"Primary extractor failed: {exc}")

                selected_artifact = primary_artifact
                selected_quality = primary_quality
                fallback_used = False
                fallback_required = (
                    primary_artifact is None
                    or primary_quality is None
                    or self._should_fallback(primary_quality.status)
                )

                if fallback_required:
                    if self.options.fallback_policy == FallbackPolicy.NEVER:
                        if primary_error is not None:
                            raise primary_error
                    elif self.fallback.is_available():
                        try:
                            fallback_artifact = self.fallback.extract(pdf_path)
                            fallback_quality = assess_quality(
                                probe, fallback_artifact.pages, self.thresholds
                            )
                            if (
                                primary_artifact is None
                                or primary_quality is None
                                or self.options.fallback_policy == FallbackPolicy.ALWAYS
                                or fallback_quality.score > primary_quality.score
                            ):
                                selected_artifact = fallback_artifact
                                selected_quality = fallback_quality
                                fallback_used = True
                            else:
                                pipeline_warnings.append(
                                    "Marker fallback was executed but did not improve the quality score; "
                                    "the PyMuPDF4LLM result was retained."
                                )
                            pipeline_warnings.extend(fallback_artifact.warnings)
                        except Exception as exc:
                            pipeline_warnings.append(f"Marker fallback failed: {exc}")
                    else:
                        pipeline_warnings.append(
                            "Fallback was requested, but marker_single is not installed."
                        )

                if selected_artifact is None or selected_quality is None:
                    if primary_error is not None:
                        raise RuntimeError(
                            f"No extractor produced output. Primary error: {primary_error}"
                        ) from primary_error
                    raise RuntimeError("No extractor produced output.")

                if selected_quality.status == QualityStatus.NEEDS_FALLBACK:
                    selected_quality.status = QualityStatus.NEEDS_REVIEW
                if selected_quality.status == QualityStatus.FAILED:
                    if selected_artifact.markdown.strip():
                        selected_quality.status = QualityStatus.NEEDS_REVIEW
                    else:
                        raise RuntimeError(
                            "Extraction failed the quality gate and returned no usable text."
                        )

                document = CanonicalDocument(
                    document_id=digest,
                    source_path=relative_source,
                    source_filename=pdf_path.name,
                    sha256=digest,
                    file_size_bytes=pdf_path.stat().st_size,
                    page_count=probe.page_count,
                    metadata=probe.metadata,
                    probe=probe,
                    extractor=ExtractorInfo(
                        name=selected_artifact.extractor_name,
                        version=selected_artifact.extractor_version,
                        fallback_used=fallback_used,
                        duration_ms=selected_artifact.duration_ms,
                        command=selected_artifact.command,
                    ),
                    quality=selected_quality,
                    pages=selected_artifact.pages,
                    markdown=selected_artifact.markdown,
                    raw_extractor_payload=selected_artifact.raw_payload,
                )
                document.quality.warnings.extend(
                    warning
                    for warning in pipeline_warnings
                    if warning not in document.quality.warnings
                )

                atomic_write_json(json_path, document)
                output_markdown: str | None = None
                if self.options.write_markdown:
                    atomic_write_text(markdown_path, document.markdown)
                    output_markdown = str(markdown_path.relative_to(output_dir))

                entry_status = (
                    EntryStatus.SUCCESS
                    if document.quality.status == QualityStatus.PASSED
                    else EntryStatus.NEEDS_REVIEW
                )
                manifest.entries.append(
                    ManifestEntry(
                        source_path=relative_source,
                        source_filename=pdf_path.name,
                        sha256=digest,
                        document_id=digest,
                        status=entry_status,
                        extractor=document.extractor.name,
                        quality_status=document.quality.status,
                        output_json=str(json_path.relative_to(output_dir)),
                        output_markdown=output_markdown,
                        warnings=document.quality.warnings,
                    )
                )
            except Exception as exc:
                manifest.entries.append(
                    ManifestEntry(
                        source_path=relative_source,
                        source_filename=pdf_path.name,
                        status=EntryStatus.FAILED,
                        error=f"{type(exc).__name__}: {exc}",
                        warnings=[traceback.format_exc(limit=3)],
                    )
                )

        atomic_write_json(output_dir / "manifest.json", manifest)
        return manifest
