# Postman/Newman: Login và Products (SCRUM-64)

Mã test case khớp `docs/test-cases-phase2.md` (nhóm TC-AUTH và TC-PRD).

## Chạy
```bash
docker compose up -d
docker compose exec -T postgres psql -U warehouse -d warehouse_db < postman/reset-test-data.sql
npm i -g newman newman-reporter-htmlextra
newman run postman/smart-warehouse.postman_collection.json -e postman/local.postman_environment.json \
  -r cli,htmlextra --reporter-htmlextra-export postman/results/newman-report.html
```
Phải chạy `reset-test-data.sql` trước mỗi lần chạy lại vì các ca khóa tài khoản (TC-AUTH-11, 12) làm `locktest` bị khóa 15 phút.

## Phạm vi
- Auth: TC-AUTH-01 đến 08, 10, 11, 12, 14, 15 (48 request cả hai nhóm).
- Products: TC-PRD-01 đến 18, thêm TC-PERM (Nhân viên thêm sản phẩm).
- Chưa tự động: TC-AUTH-09 (token hết hạn) và TC-AUTH-13 (chờ hết khóa) cần chờ thời gian, làm bằng tay hoặc pytest.
- Chưa có trong bộ này: TC-PRD-19 đến 23 (PUT, DELETE).

## Kết quả chạy 18/12/2026 (API thật + PostgreSQL, không có RabbitMQ)
48 request, 61 assertion, **60 đạt, 1 lỗi**: TC-AUTH-06 (xem bên dưới).
