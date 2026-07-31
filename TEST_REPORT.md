# Test report

Ngày chạy: 2026-07-29

## Đã chạy trong môi trường build

```text
PYTHONPATH=src pytest -q
.......s
7 passed, 1 skipped
```

Đã kiểm tra thêm:

- `python -m compileall -q src` thành công.
- Probe PDF mẫu 2 trang trả `mode=digital`, page count đúng và không có ký tự lỗi.
- Unit tests bao phủ discovery, probe, quality gate, duplicate detection, canonical corpus validation, Marker pagination parser và fallback khi primary extractor lỗi.

## Test bị skip trong môi trường build

Integration test gọi PyMuPDF4LLM thật bị skip vì container build không có package `pymupdf4llm` và không truy cập được PyPI. Dependency đã được pin ở `1.28.0`; GitHub Actions và `scripts/smoke_test.*` sẽ chạy integration test sau khi dependency được cài trên máy của bạn.
