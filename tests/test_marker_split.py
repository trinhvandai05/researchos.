from researchos_pdf_phase1.extractors.marker_cli_extractor import MarkerCLIExtractor


def test_marker_paginated_markdown_split() -> None:
    markdown = "\n1\n------------------------------------------------\nPage one\n\n2\n------------------------------------------------\nPage two\n"
    pages = MarkerCLIExtractor._split_pages(markdown)
    assert [page.page_number for page in pages] == [1, 2]
    assert pages[0].markdown == "Page one"
    assert pages[1].markdown == "Page two"
