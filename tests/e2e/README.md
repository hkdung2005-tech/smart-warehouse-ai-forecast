# End-to-End Tests (UI)

Thư mục dành cho kiểm thử giao diện E2E bằng Playwright (sẽ triển khai ở ticket SCRUM-65).

- Nếu viết bằng pytest-playwright trong thư mục này, các test sẽ tự động được gắn marker `e2e` bởi `tests/conftest.py`.
- Chạy riêng nhóm này bằng:
  ```bash
  make test-e2e
  # hoặc
  python -m pytest -m e2e
  ```
