# Postman/Newman: Bộ API test giai đoạn 2 (SCRUM-64)

Mã test case khớp `docs/test-cases-phase2.md` (đủ 8 nhóm API: Auth, Products, Stock, Sales CSV, Forecasts, Purchase Orders, Alerts, Audit Logs + Permissions).

## Chạy
```bash
docker compose up -d
# Nếu dùng volume PostgreSQL cũ từ Giai đoạn 1, chạy thêm db/init.sql (idempotent) một lần:
docker compose exec -T postgres psql -U warehouse -d warehouse_db < db/init.sql
# Reset dữ liệu thử trước mỗi lần chạy lại:
docker compose exec -T postgres psql -U warehouse -d warehouse_db < postman/reset-test-data.sql

npm i -g newman newman-reporter-htmlextra
newman run postman/smart-warehouse.postman_collection.json -e postman/local.postman_environment.json \
  -r "cli,htmlextra" --reporter-htmlextra-export postman/results/newman-report.html
```
*(Trên PowerShell Windows: dùng `Get-Content postman\reset-test-data.sql -Raw | docker compose exec -T postgres psql -U warehouse -d warehouse_db` và nhớ bọc `"cli,htmlextra"` trong dấu ngoặc kép).*

Phải chạy `reset-test-data.sql` trước mỗi lần chạy lại vì các ca khóa tài khoản (`TC-AUTH-11`, `12`) làm `locktest` bị khóa 15 phút và các SKU tạo mới (`SKU-001`, `SKU-STK`, `SKU-PO`, ...) cần reset sạch.

## Phạm vi (10 thư mục, 132 requests, 176 assertions)
- **Auth** (`TC-AUTH-01` đến `08`, `10`, `11`, `12`, `14`, `15`).
- **Products** (`TC-PRD-01` đến `18`, thêm `TC-PERM` nhân viên tạo sản phẩm).
- **Products (PUT & DELETE)** (`TC-PRD-19`, `20`, `21`, `23`, `TC-PERM-01`).
- **Stock** (`TC-STK-01` đến `09`, `TC-PRD-22` xóa SKU đã có phiếu, `TC-PERM-06b`).
- **Sales CSV** (`TC-CSV-01` đến `10`, `12`, `TC-PERM-02`), dùng file mẫu thật trong `postman/fixtures/`.
- **Forecasts** (`TC-FC-10`, `11`, `12`, `15`, `TC-PERM-03`).
- **Purchase Orders** (`TC-PO-01` đến `18`, `TC-PERM-04`, `TC-PERM-06c`).
- **Alerts** (`TC-ALR-01` đến `05`).
- **Audit Logs** (`TC-AUD-01/02/03/04/05/06`, `TC-PERM-05`).
- **Permissions (No Token)** (`TC-PERM-08`: gọi 7 nhóm endpoint không kèm token → 401).

**Chưa tự động trong Newman (làm bằng pytest/Testcontainers hoặc tay):**
- Cần chờ thời gian: `TC-AUTH-09` (token hết hạn), `TC-AUTH-13` (chờ hết khóa).
- Cần transaction/concurrency hoặc tắt RabbitMQ/Mock Gemini: `TC-STK-10`, `TC-STK-11`, `TC-CSV-11`, `TC-FC-13`, `TC-FC-14`, `TC-FC-16..19`, `TC-PO-19`.

## Kết quả chạy 23/12/2026 (commit `main` `388ca14`, full Docker stack)
- Tổng: **132 requests, 176 assertions** — **173 đạt, 3 lỗi** (`13.4s`, avg `16ms`).
- Báo cáo HTML: `postman/results/newman-report.html`.
- Kiểm chứng thêm trong DB sau `TC-FC-10`: job dự báo `SKU-001` đã qua RabbitMQ → Worker → Mock Gemini và chuyển `completed` (`forecast_qty = 13`, `suggested_qty = 8`).

### 3 lỗi lệch API contract phát hiện được (giữ nguyên assertion, không hạ tiêu chí)
1. **`TC-AUTH-06`**: `POST /auth/login` với body không phải JSON (`abc`) trả **`422`** (mặc định FastAPI) thay vì **`400`** như `api-contract-phase2.md` mục 1. *(Đã ghi nhận từ đợt chạy 18/12/2026).*
2. **`TC-AUD-05a`**: `PUT /audit-logs/1` trả **`404`** thay vì **`405`** như `api-contract-phase2.md` mục 3.13 (chưa khai báo route `/audit-logs/{id}` nên FastAPI trả 404 thay vì 405).
3. **`TC-AUD-05b`**: `DELETE /audit-logs/1` trả **`404`** thay vì **`405`** (cùng nguyên nhân với `TC-AUD-05a`).

**Trạng thái xử lý:** API đã được chỉnh theo contract: JSON sai cú pháp tại `POST /auth/login` trả `400`; `PUT`/`DELETE /audit-logs/{id}` trả `405`. Các con số 173/176 ở trên là kết quả lịch sử; cần chạy lại Newman để cập nhật tổng kết.
