from __future__ import annotations

import importlib.metadata
import json
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from . import __version__
from .config import FallbackPolicy, PipelineOptions
from .pipeline import PipelineRunner
from .probe import probe_pdf
from .validation import validate_corpus

app = typer.Typer(
    name="researchos-pdf",
    help="ResearchOS Phase 1: discover, validate, extract, quality-check, and export PDF corpus.",
    no_args_is_help=True,
)
console = Console()


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


@app.command()
def doctor() -> None:
    """Check the local runtime and optional Marker fallback."""
    table = Table(title=f"ResearchOS PDF Phase 1 v{__version__}")
    table.add_column("Component")
    table.add_column("Status")
    table.add_column("Version / path")

    checks = [
        ("Python", sys.version_info >= (3, 10), sys.version.split()[0]),
        ("PyMuPDF", _package_version("pymupdf") is not None, _package_version("pymupdf") or "missing"),
        (
            "PyMuPDF4LLM",
            _package_version("pymupdf4llm") is not None,
            _package_version("pymupdf4llm") or "missing",
        ),
        ("Marker (optional)", shutil.which("marker_single") is not None, shutil.which("marker_single") or "not installed"),
    ]
    for component, ok, detail in checks:
        table.add_row(component, "OK" if ok else "MISSING", detail)
    console.print(table)

    mandatory_ok = all(ok for component, ok, _ in checks if component != "Marker (optional)")
    if not mandatory_ok:
        raise typer.Exit(code=1)


@app.command("probe")
def probe_command(
    pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Inspect a PDF without running the advanced extractor."""
    result = probe_pdf(pdf)
    console.print_json(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))


@app.command("extract")
def extract_command(
    input_dir: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
    output_dir: Annotated[Path, typer.Option("--output", "-o")],
    recursive: Annotated[bool, typer.Option("--recursive/--no-recursive")] = True,
    write_markdown: Annotated[bool, typer.Option("--write-markdown/--no-write-markdown")] = True,
    resume: Annotated[bool, typer.Option("--resume/--no-resume")] = True,
    fallback: Annotated[FallbackPolicy, typer.Option(case_sensitive=False)] = FallbackPolicy.AUTO,
    marker_mode: Annotated[str, typer.Option(help="Marker mode: fast or balanced.")] = "fast",
    marker_disable_ocr: Annotated[
        bool,
        typer.Option(
            "--marker-disable-ocr/--marker-enable-vlm",
            help="Disable Marker VLM/OCR for the low-resource born-digital path.",
        ),
    ] = True,
    max_files: Annotated[int | None, typer.Option(min=1)] = None,
) -> None:
    """Extract every PDF in a folder into canonical JSON and optional Markdown."""
    options = PipelineOptions(
        recursive=recursive,
        write_markdown=write_markdown,
        resume=resume,
        fallback_policy=fallback,
        marker_mode=marker_mode,
        marker_disable_ocr=marker_disable_ocr,
        max_files=max_files,
    )
    manifest = PipelineRunner(options=options).run(input_dir, output_dir)

    table = Table(title="Phase 1 extraction result")
    table.add_column("Status")
    table.add_column("Count", justify="right")
    for status, count in manifest.summary.items():
        table.add_row(status, str(count))
    console.print(table)
    console.print(f"Manifest: [bold]{(output_dir / 'manifest.json').resolve()}[/bold]")

    if manifest.summary["failed"]:
        raise typer.Exit(code=2)


@app.command("validate")
def validate_command(
    output_dir: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
) -> None:
    """Validate a generated corpus and its manifest."""
    valid, errors = validate_corpus(output_dir)
    if valid:
        console.print("[green]Corpus is valid.[/green]")
        return
    for error in errors:
        console.print(f"[red]- {error}[/red]")
    raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
