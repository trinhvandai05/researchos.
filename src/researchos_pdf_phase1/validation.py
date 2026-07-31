from __future__ import annotations

from pathlib import Path

from pydantic import ValidationError

from .io_utils import read_json
from .models import CanonicalDocument, CorpusManifest, EntryStatus


def validate_corpus(output_dir: Path) -> tuple[bool, list[str]]:
    output_dir = output_dir.resolve()
    errors: list[str] = []
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.exists():
        return False, [f"Missing manifest: {manifest_path}"]

    try:
        manifest = CorpusManifest.model_validate(read_json(manifest_path))
    except (OSError, ValueError, ValidationError) as exc:
        return False, [f"Invalid manifest: {exc}"]

    for entry in manifest.entries:
        if entry.status in {EntryStatus.DUPLICATE, EntryStatus.FAILED}:
            continue
        if not entry.output_json:
            errors.append(f"{entry.source_path}: output_json is missing.")
            continue
        document_path = output_dir / entry.output_json
        if not document_path.exists():
            errors.append(f"{entry.source_path}: missing {document_path}.")
            continue
        try:
            document = CanonicalDocument.model_validate(read_json(document_path))
        except (OSError, ValueError, ValidationError) as exc:
            errors.append(f"{entry.source_path}: invalid canonical JSON: {exc}")
            continue
        if entry.sha256 and document.sha256 != entry.sha256:
            errors.append(f"{entry.source_path}: SHA-256 mismatch between manifest and document.")
        if document.page_count != len(document.pages):
            errors.append(
                f"{entry.source_path}: source page_count={document.page_count}, "
                f"canonical pages={len(document.pages)}."
            )
        if entry.output_markdown and not (output_dir / entry.output_markdown).exists():
            errors.append(f"{entry.source_path}: missing Markdown output.")

    return not errors, errors
