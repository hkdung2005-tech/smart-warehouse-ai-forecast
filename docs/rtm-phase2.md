# Ma trận truy vết yêu cầu - test case (RTM) - Giai đoạn 2

- **Mã ticket:** SCRUM-44. **Người soạn:** Dung. **Ngày:** 17/12/2026. **Phiên bản:** 1.0
- Nguồn yêu cầu: `user-stories-phase2.md` (FR-09 đến FR-19, NFR-06, NFR-07) và `SRS.md` (FR-01 đến FR-08, NFR-01 đến NFR-05).
- Chi tiết test case: `test-cases-phase2.md` (giai đoạn 2) và `test-cases.md` (giữa kỳ).
- Quy trình RTM: khởi tạo từ yêu cầu (giai đoạn 1), nối mã TC (giai đoạn 3, đã làm ở bản này), cập nhật Pass/Fail sau mỗi đợt chạy (giai đoạn 5).

## 1. Yêu cầu giai đoạn 2

| Yêu cầu | Nội dung | Story | Test case | Kỹ thuật | Số TC | Kết quả |
|---|---|---|---|---|---|---|
| FR-09 | Đăng nhập bằng tài khoản có sẵn, mỗi tài khoản một vai | US-07 | TC-AUTH-01 đến 07; TC-E2E-01 đến 03 | E2E, EP, NEG | 10 | Chưa chạy |
| FR-10 | Khóa tài khoản 15 phút sau 5 lần sai liên tiếp | US-08 | TC-AUTH-10 đến 15; TC-AUD-06; TC-E2E-03 | BVA, E2E, EP, ST | 8 | Chưa chạy |
| FR-11 | Quản lý sản phẩm: thêm, sửa, xóa, xem, tìm | US-09 | TC-PRD-01 đến 23; TC-E2E-04, 05 | BVA, E2E, EP | 25 | Chưa chạy |
| FR-12 | Phiếu nhập và phiếu xuất; tồn tự cập nhật; không xuất quá tồn | US-10, US-11 | TC-STK-01 đến 11; TC-PO-19; TC-E2E-06 | BVA, E2E, EP, NEG, ST | 13 | Chưa chạy |
| FR-13 | Tải file CSV dữ liệu bán hàng, kiểm tra định dạng và nội dung | US-12 | TC-CSV-01 đến 12; TC-E2E-07 | BVA, DT, E2E, EP | 13 | Chưa chạy |
| FR-14 | Dự báo số lượng bán tuần tới, xử lý bất đồng bộ qua RabbitMQ | US-13 | TC-FC-01 đến 06, 10 đến 19; TC-PO-19; TC-E2E-08 | BVA, E2E, EP, NEG, ST | 18 | Chưa chạy |
| FR-15 | Tạo đề xuất nhập hàng từ kết quả dự báo | US-14 | TC-FC-07 đến 09, 14; TC-PO-04, 05, 19; TC-E2E-08 | BVA, E2E, EP, ST | 8 | Chưa chạy |
| FR-16 | Duyệt hoặc từ chối đơn nhập theo ngưỡng giá trị; chuyển trạng thái đúng thứ tự | US-15 | TC-PO-01 đến 03, 06 đến 19; TC-E2E-08 | BVA, DT, E2E, EP, ST | 18 | Chưa chạy |
| FR-17 | Cảnh báo sản phẩm có tồn nhỏ hơn hoặc bằng ngưỡng tối thiểu | US-16 | TC-ALR-01 đến 05 | BVA, ST | 5 | Chưa chạy |
| FR-18 | Audit log mọi thao tác thay đổi dữ liệu | US-17 | TC-AUD-01 đến 07 | DT, EP, NEG | 7 | Chưa chạy |
| FR-19 | Phân quyền theo vai cho mọi API (401, 403) | US-07, US-09 đến US-17 | TC-AUTH-07 đến 09; TC-PERM-01 đến 09; TC-CSV-12; TC-PO-10; TC-AUD-04; TC-E2E-02, 05 | DT, E2E, NEG | 17 | Chưa chạy |
| NFR-06 | Độ phủ mã nguồn từ 90% trở lên | - | TC-COV-01 | WB | 1 | Chưa chạy |
| NFR-07 | Báo cáo response time và throughput ở mức tải 1x và 10x bằng k6 | - | TC-PRF-01, 02 | PERF | 2 | Chưa chạy |

## 2. Yêu cầu giai đoạn 1 (hồi quy)

Test case giữa kỳ (26 TC, chi tiết trong `test-cases.md`). Kết quả giữa kỳ theo phiếu SCRUM-27 (v1.2). Ba lỗi đã được sửa và merge ngày 14/12/2026; **đã chạy lại ngày 17/12/2026 (SCRUM-61, Đoàn), cả 3 Pass, bằng chứng trong `docs/test-evidence/`**.

| Yêu cầu | Nội dung | Test case | Kết quả |
|---|---|---|---|
| FR-01 | Gửi yêu cầu, trả `job_id` | TC-API-01, 02, 03, 04, 05, 07 | Pass giữa kỳ; TC-API-07 Fail giữa kỳ (SCRUM-34), chạy lại 17/12: **Pass** |
| FR-02 | Tra cứu trạng thái job | TC-GET-01, 02, 03, 04 | Pass giữa kỳ |
| FR-03 | Đưa vào RabbitMQ, Worker xử lý | TC-WRK-01, 02, 04, TC-INF-02 | Pass giữa kỳ |
| FR-04 | Rate-limit, request chờ trong queue | TC-RL-01, 02 | Pass giữa kỳ |
| FR-05 | Retry 3 lần, backoff 1s/2s/4s | TC-RTY-01, 02, 03, TC-DLQ-02 | Pass giữa kỳ |
| FR-06 | Chuyển message lỗi vào DLQ | TC-DLQ-01, TC-WRK-03 | Pass giữa kỳ |
| FR-07 | Đưa message từ DLQ về queue chính | TC-DLQ-03 | Fail giữa kỳ (SCRUM-36); chạy lại 17/12: **Pass** |
| FR-08 | Lưu trạng thái, kết quả vào PostgreSQL | TC-API-05, TC-WRK-01, 02 | Pass giữa kỳ |
| NFR-01 | Chịu tải gấp 10 lần | TC-NFR-01 (Locust); TC-PRF-02, 03 (k6) | TC-NFR-01 Fail giữa kỳ (SCRUM-35); chạy lại 17/12: **Pass** |
| NFR-02 | API trả `job_id` dưới 1 giây | TC-API-01; TC-PRF-01, 02 | Pass giữa kỳ; k6 chưa chạy |
| NFR-03 | Không mất message | TC-RL-02, TC-NFR-01, TC-API-07; TC-PRF-03 | Kiểm thử một phần; rủi ro R-01 chưa kiểm thử |
| NFR-04 | Chạy bằng một lệnh `docker compose up` | TC-INF-01, 02, TC-API-06 | Pass giữa kỳ |
| NFR-05 | Không vượt giới hạn gọi Gemini | TC-RL-01 | Pass giữa kỳ |

## 3. Tổng hợp độ phủ

- Yêu cầu giai đoạn 2 trong phạm vi: **13**, có test case: **13** (độ phủ **100%**).
- Yêu cầu giai đoạn 1 trong phạm vi: 13 (FR-01 đến 08, NFR-01 đến 05), đều có test case (100%).
- Test case giai đoạn 2: **132**; giữa kỳ: 26.
- Theo loại (giai đoạn 2): API 100, E2E 10, IT 9, Unit 10, Perf 3.
- Theo kỹ thuật (giai đoạn 2): EP 48, NEG 14, BVA 35, ST 7, DT 16, E2E 8, PERF 3, WB 1.
- Theo mức ưu tiên: High 83, Medium 38, Low 11.
- Trạng thái hiện tại: toàn bộ test case giai đoạn 2 **Chưa chạy** (chưa có code đủ để chạy). Cập nhật cột Kết quả mỗi đợt chạy, kèm ngày, mã commit và đường dẫn bằng chứng.

## 4. Cập nhật kết quả (điền sau mỗi đợt chạy)

| Đợt | Ngày chạy | Commit | Người chạy | Pass | Fail | Blocked | Ghi chú |
|---|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |
