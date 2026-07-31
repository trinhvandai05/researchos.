# ResearchOS — Phase 1 PDF Read & Advanced Text Extraction

Pipeline cho **born-digital/full PDF có text layer**:

```text
PDF folder
  -> discover + SHA-256 deduplicate
  -> validate + lightweight page probe
  -> PyMuPDF4LLM layout-aware extraction
  -> quality gate
  -> Marker fallback (optional, only when needed)
  -> canonical JSON + optional Markdown + manifest
```

Phase này không triển khai GROBID, citation graph hoặc OCR pipeline riêng. `scan folder` nghĩa là duyệt thư mục để tìm PDF.

## 1. Chức năng đã triển khai

- Quét thư mục PDF, hỗ trợ recursive và đuôi `.pdf`/`.PDF`.
- SHA-256 và loại file trùng trong cùng một corpus run.
- Kiểm tra file mở được, page count, password/encryption và text-layer coverage.
- Probe theo từng trang: ký tự, từ, text block, ảnh, vector drawing, tỷ lệ ký tự lỗi và dấu hiệu multi-column.
- PyMuPDF4LLM là extractor mặc định; OCR bị tắt vì đầu vào Phase 1 là full PDF có text layer.
- Quality gate: page coverage, empty pages, average text, ký tự `�`, repeated headers/footers.
- Marker CLI là fallback tùy chọn. Mặc định `fast + --disable_ocr` để tiết kiệm CPU/RAM.
- Canonical JSON có provenance, page Markdown, layout boxes, raw extractor payload và quality metrics.
- Markdown chỉ là output phụ; JSON là canonical output.
- Resume, corpus validation, doctor command và automated tests.

## 2. Yêu cầu hệ thống

- Python **3.10–3.13**; khuyến nghị Python 3.11 hoặc 3.12.
- RAM tối thiểu khoảng 4 GB cho đường PyMuPDF4LLM; Marker cần nhiều hơn và có thể tải model ở lần đầu.
- Không cần GPU cho đường mặc định.

> Lưu ý giấy phép: PyMuPDF/PyMuPDF4LLM dùng AGPL hoặc giấy phép thương mại của Artifex. Hãy kiểm tra nghĩa vụ giấy phép nếu tích hợp vào sản phẩm đóng/proprietary. Marker code là Apache-2.0, nhưng model weights có điều khoản riêng.

## 3. Cài đặt nhanh — Linux/macOS

```bash
cd researchos_pdf_phase1
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
researchos-pdf doctor
```

Cài Marker fallback, chỉ khi cần:

```bash
pip install -e ".[marker,dev]"
researchos-pdf doctor
```

## 4. Cài đặt nhanh — Windows PowerShell

```powershell
cd researchos_pdf_phase1
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
researchos-pdf doctor
```

Marker tùy chọn:

```powershell
pip install -e ".[marker,dev]"
researchos-pdf doctor
```

Nếu PowerShell chặn activation script:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

## 5. Chạy Phase 1

Đặt PDF vào một thư mục, ví dụ:

```text
data/papers/
  paper_01.pdf
  paper_02.pdf
  subfolder/paper_03.pdf
```

Chạy cấu hình ít tài nguyên, không dùng Marker:

```bash
researchos-pdf extract data/papers --output data/corpus --fallback never
```

Chạy production mặc định: PyMuPDF4LLM trước, Marker khi quality gate yêu cầu và Marker đã được cài:

```bash
researchos-pdf extract data/papers --output data/corpus --fallback auto
```

Buộc benchmark Marker cho mọi file:

```bash
researchos-pdf extract data/papers \
  --output data/corpus_marker \
  --fallback always \
  --marker-mode fast \
  --marker-disable-ocr \
  --no-resume
```

Với PDF nặng công thức và có GPU/RAM đủ, cho phép Marker VLM:

```bash
researchos-pdf extract data/papers \
  --output data/corpus_vlm \
  --fallback always \
  --marker-mode balanced \
  --marker-enable-vlm \
  --no-resume
```

## 6. Kiểm tra một PDF trước khi chạy

```bash
researchos-pdf probe data/papers/paper_01.pdf
```

Kết quả chứa:

- `mode`: `digital`, `mixed`, `image_only`, `encrypted`, `invalid`;
- `nonempty_page_ratio`;
- `average_chars_per_page`;
- `multicolumn_page_ratio`;
- page-level diagnostics.

Phase này kỳ vọng `mode=digital`. File `mixed` hoặc `image_only` được flag để review, không tự OCR.

## 7. Output

```text
data/corpus/
  manifest.json
  documents/
    <sha256>.json
  markdown/
    <sha256>.md
```

`manifest.json` ghi trạng thái từng PDF:

- `success`: qua quality gate;
- `needs_review`: có output nhưng cần kiểm tra;
- `duplicate`: trùng checksum;
- `skipped`: output cũ hợp lệ được tái sử dụng;
- `failed`: file hỏng, encrypted hoặc extractor lỗi.

Canonical document chứa:

```json
{
  "document_id": "<sha256>",
  "source_path": "paper_01.pdf",
  "page_count": 12,
  "probe": {},
  "extractor": {
    "name": "pymupdf4llm",
    "version": "1.28.0",
    "fallback_used": false
  },
  "quality": {
    "status": "passed",
    "score": 1.0
  },
  "pages": [
    {
      "page_number": 1,
      "markdown": "...",
      "page_boxes": []
    }
  ],
  "markdown": "...",
  "raw_extractor_payload": {}
}
```

## 8. Test

Unit/integration tests không cần Marker:

```bash
pytest
```

Có coverage:

```bash
pytest --cov=researchos_pdf_phase1 --cov-report=term-missing
```

Smoke test Linux/macOS — tạo PDF mẫu, extract và validate:

```bash
./scripts/smoke_test.sh
```

Smoke test Windows:

```powershell
.\scripts\smoke_test.ps1
```

Validate corpus đã tạo:

```bash
researchos-pdf validate data/corpus
```

## 9. Acceptance test đề xuất với corpus thật

Chuẩn bị 20–30 paper đại diện, bao gồm single-column, two-column, bảng và công thức. Chạy:

```bash
researchos-pdf extract benchmark/papers \
  --output benchmark/pymupdf4llm \
  --fallback never \
  --no-resume

researchos-pdf extract benchmark/papers \
  --output benchmark/marker \
  --fallback always \
  --marker-mode fast \
  --marker-disable-ocr \
  --no-resume
```

Review thủ công tối thiểu các phần sau trên mỗi paper:

1. Abstract, section headings và reading order.
2. Một bảng quan trọng.
3. Một trang hai cột.
4. Một trang có công thức.
5. References không bị trộn vào body.

Chỉ bật Marker tự động sau khi xác định quality thresholds phù hợp với corpus của lab.

## 10. Exit criteria Phase 1

- Tất cả PDF hợp lệ có record trong `manifest.json`.
- File trùng được nhận diện bằng SHA-256.
- Mỗi document JSON giữ đúng page count hoặc bị flag.
- JSON validate được bằng Pydantic schema.
- Mỗi output ghi extractor/version/duration và quality metrics.
- Corpus validator pass.
- Các file `needs_review` có warning cụ thể thay vì bị chấp nhận âm thầm.
