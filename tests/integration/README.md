# Integration Tests

Thư mục dành cho kiểm thử tích hợp (`pytest` + Testcontainers for Python với PostgreSQL và RabbitMQ), do Bảo và Chấn bổ sung theo `docs/test-plan.md`.

- Tất cả file test đặt trong `tests/integration/` sẽ tự động được gắn marker `integration` bởi `tests/conftest.py`.
- Chạy riêng nhóm này bằng:
  ```bash
  make test-integration
  # hoặc
  python -m pytest -m integration
  ```
