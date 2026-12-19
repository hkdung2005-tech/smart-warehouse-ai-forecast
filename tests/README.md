# Khung kiểm thử tự động & Coverage (SCRUM-62)

## 1. Cấu trúc thư mục

```text
tests/
├── conftest.py          # Tự động gắn marker unit/integration/e2e theo thư mục & cấu hình sys.path
├── unit/                # Unit test (nhanh, không cần Docker)
├── integration/         # Integration test (PostgreSQL/RabbitMQ qua Testcontainers)
└── e2e/                 # UI E2E test (Playwright - SCRUM-65)
```

File cấu hình ở root:
- `pyproject.toml`: cấu hình `pytest` (`testpaths`, `pythonpath`, `markers`, `--strict-markers`) và `coverage` (`branch = true`, `htmlcov/`).
- `Makefile`: các target chuẩn (`make test`, `make test-unit`, `make test-integration`, `make test-e2e`, `make coverage`, `make coverage-check`, `make clean`).
- `requirements-dev.txt`: cài gộp dependency của `api`, `worker`, cộng `pytest`, `pytest-cov`, `httpx`, `testcontainers`.

## 2. Cài đặt môi trường test

Khuyến nghị dùng virtual environment `.venv` (đã nằm trong `.gitignore`):

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

**Linux / macOS / WSL:**
```bash
python3 -m venv .venv
source .venv/bin/activate
make install
```

## 3. Cách chạy test và xem báo cáo coverage

**Dùng `Makefile` (Linux / macOS / WSL / Git Bash có `make`):**
```bash
make test              # Chạy unit test + xuất coverage (terminal, htmlcov/, coverage.xml)
make test-unit         # Chỉ chạy unit test
make test-integration  # Chỉ chạy integration test
make test-e2e          # Chỉ chạy E2E test
make coverage-check    # Kiểm tra ngưỡng coverage >= 90% (theo test-plan.md)
make clean             # Xóa htmlcov/, coverage.xml, .coverage, .pytest_cache/
```

**Trên Windows PowerShell (không có `make`):**
```powershell
.\.venv\Scripts\python.exe -m pytest -m unit --cov=core --cov=api --cov=worker --cov-branch --cov-report=term-missing --cov-report=html --cov-report=xml
```

Mở báo cáo HTML tại: `htmlcov/index.html` (các artifact `htmlcov/`, `.coverage`, `coverage.xml`, `.pytest_cache/` đều đã được `.gitignore`).

## 4. Kết quả đo baseline (19/12/2026, commit `300dd9b`)

- **Unit test:** `51 passed, 0 failed` (3.52s)
- **Tổng độ phủ (line + branch):** **59%** (`790` statements, `316` miss, `150` branches, `30` partial)

| Module | Stmts | Miss | Branch | BrPart | Cover | Ghi chú |
|---|---:|---:|---:|---:|---:|---|
| `core/sales_csv.py` | 48 | 1 | 18 | 1 | 97% | Đã đạt >= 90% |
| `api/dependencies.py` | 62 | 3 | 14 | 3 | 92% | Đã đạt >= 90% |
| `core/forecast.py` | 13 | 1 | 4 | 1 | 88% | Thiếu nhánh biên |
| `worker/forecast_runner.py` | 41 | 5 | 12 | 3 | 85% | |
| `api/routers/sales.py` | 43 | 8 | 6 | 0 | 84% | |
| `api/routers/auth.py` | 48 | 7 | 10 | 3 | 83% | |
| `api/routers/stock.py` | 64 | 9 | 14 | 4 | 83% | |
| `worker/config.py` | 19 | 3 | 2 | 1 | 81% | |
| `api/routers/products.py` | 117 | 25 | 12 | 6 | 76% | |
| `worker/__main__.py` | 128 | 66 | 28 | 8 | 46% | Cần thêm unit/integration test |
| `worker/queues.py` | 6 | 4 | 2 | 0 | 25% | Cần integration test RabbitMQ |
| `worker/gemini_client.py` | 26 | 19 | 8 | 0 | 21% | Cần unit test (mock HTTP/timeout) |
| `worker/database.py` | 46 | 36 | 10 | 0 | 18% | Cần integration test PostgreSQL |
| `api/main.py` | 123 | 123 | 10 | 0 | 0% | Chưa có test cho `/health`, `/jobs` |
| `api/routers/alerts.py`, `audit.py`, `orders.py` | 6 | 6 | 0 | 0 | 0% | Đang là stub 5 dòng, chưa triển khai |

Mục tiêu cuối kỳ trong `docs/test-plan.md` là **>= 90%** (`make coverage-check`); các module còn thấp sẽ tiếp tục tăng khi Bảo, Đại và Chấn bổ sung unit/integration test.
