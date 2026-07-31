from pathlib import Path

from researchos_pdf_phase1.discovery import discover_pdfs


def test_discover_pdfs_is_case_insensitive(tmp_path: Path) -> None:
    (tmp_path / "a.pdf").write_bytes(b"x")
    (tmp_path / "b.PDF").write_bytes(b"x")
    (tmp_path / "c.txt").write_text("x")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "d.pdf").write_bytes(b"x")

    assert len(discover_pdfs(tmp_path, recursive=True)) == 3
    assert len(discover_pdfs(tmp_path, recursive=False)) == 2
