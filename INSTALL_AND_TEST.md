# Hướng dẫn cài đặt và kiểm thử

## Cài đặt khuyến nghị

Dùng Python 3.11 hoặc 3.12.

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
researchos-pdf doctor
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
researchos-pdf doctor
```

## Marker fallback tùy chọn

```bash
pip install -e ".[marker,dev]"
```

Marker 2.0.0 có thể tải model ở lần chạy đầu. Với máy ít tài nguyên, dùng:

```bash
--marker-mode fast --marker-disable-ocr
```

## Kiểm thử tự động

```bash
pytest
pytest --cov=researchos_pdf_phase1 --cov-report=term-missing
```

Test `test_real_pymupdf4llm_extraction` tự chạy khi `pymupdf4llm` đã được cài; nếu chưa cài, pytest đánh dấu `skipped`.

## Smoke test end-to-end

Linux/macOS:

```bash
./scripts/smoke_test.sh
```

Windows:

```powershell
.\scripts\smoke_test.ps1
```

Smoke test thực hiện:

1. chạy unit tests;
2. kiểm tra dependency bằng `doctor`;
3. tạo PDF text-layer 2 trang;
4. extract bằng PyMuPDF4LLM;
5. kiểm tra canonical JSON và Markdown;
6. validate corpus.

## Test với PDF thật

```bash
researchos-pdf probe ./papers/paper.pdf
researchos-pdf extract ./papers --output ./corpus --fallback never --no-resume
researchos-pdf validate ./corpus
```

Sau đó mở:

```text
corpus/manifest.json
corpus/documents/<sha256>.json
corpus/markdown/<sha256>.md
```

Acceptance checks thủ công:

- page count đúng;
- Abstract và headings đúng thứ tự;
- two-column không bị trộn dòng;
- bảng quan trọng vẫn đọc được;
- công thức không tạo lượng lớn ký tự lỗi;
- references không chen vào body;
- file lỗi được gắn `needs_review` hoặc `failed`, không âm thầm pass.
