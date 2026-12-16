# Test Plan - Smart Warehouse AI Forecast (giai đoạn 2)

Nguồn yêu cầu: `SRS.md`, `user-stories.md`, `user-stories-phase2.md`, `api-contract-phase2.md`.

## 1. Giới thiệu và mục tiêu
Kiểm thử hệ thống quản lý kho có dự báo nhập hàng bằng AI: đăng nhập theo vai, sản phẩm, nhập/xuất kho, tải dữ liệu bán hàng, dự báo bất đồng bộ qua RabbitMQ (rate-limit, retry, DLQ), đơn nhập và duyệt, cảnh báo, audit log.

Mục tiêu: (1) phủ 100% yêu cầu trong phạm vi bằng RTM; (2) coverage mã nguồn từ 90% trở lên; (3) có báo cáo response time và throughput ở mức tải 1x và 10x; (4) đưa ra khuyến nghị release dựa trên số liệu thật.

## 2. Phạm vi kiểm thử (Features to be tested)
| Module | Yêu cầu | Ghi chú |
|---|---|---|
| Xác thực, phân quyền | FR-09, FR-10, FR-19 | Bao gồm khóa tài khoản |
| Sản phẩm | FR-11 | Thêm, sửa, xóa, xem, tìm |
| Nhập/xuất kho | FR-12 | Biên tồn |
| Tải CSV bán hàng | FR-13 | Định dạng và nội dung file |
| Dự báo và đề xuất nhập | FR-14, FR-15 | Hàm tính thuần và luồng bất đồng bộ |
| Duyệt đơn nhập | FR-16 | Ngưỡng giá trị, chuyển trạng thái |
| Cảnh báo, audit log | FR-17, FR-18 | |
| Pipeline RabbitMQ | FR-01 đến FR-08 | Đã có từ giữa kỳ, kiểm thử hồi quy |
| Phi chức năng | NFR-01 đến NFR-07 | Tải 10x, không mất message, coverage |

## 3. Hạng mục không kiểm thử (Features not to be tested)
| Hạng mục | Lý do |
|---|---|
| Chất lượng nội dung Gemini trả lời | Nội dung phi xác định; chỉ kiểm tra định dạng, lỗi, retry |
| Độ chính xác dự báo so với thực tế | Hàm dự báo kiểm thử theo công thức (đúng tính toán), không đánh giá chất lượng mô hình |
| Bảo mật mức xâm nhập (penetration test) | Ngoài phạm vi môn học; chỉ kiểm tra xác thực và phân quyền |
| Kubernetes, MongoDB | Để dành cho project tháng 1 |
| Tương thích nhiều trình duyệt, thiết bị di động | Chỉ kiểm tra trên Chrome bản mới nhất |
| Hạ tầng Render, Supabase, CloudAMQP | Dịch vụ bên thứ ba; chỉ kiểm tra khói (smoke) |

## 4. Cách tiếp cận
**Mức kiểm thử và công cụ**
| Loại | Công cụ | Người phụ trách chính |
|---|---|---|
| Unit | pytest, unittest.mock | Bảo, Đại (mỗi người cho phần của mình) |
| Integration | pytest + Testcontainers for Python (PostgreSQL, RabbitMQ) | Bảo, Chấn |
| API | Postman + Newman | Đoàn, Dung |
| UI E2E | Playwright | Đoàn |
| Performance | k6 (mức 1x: 3 người dùng; 10x: 30 người dùng; mỗi mức 60 giây) | Đoàn |
| Độ phủ | pytest-cov, báo cáo HTML | Cả nhóm |

*Hệ thống viết bằng Python nên nhóm dùng pytest (thay JUnit 5), unittest.mock (thay Mockito), pytest-cov (thay JaCoCo), Testcontainers for Python (thay Testcontainers Java). Đây là công cụ tương đương cùng chức năng. Các công cụ gọi qua HTTP (Postman, Playwright, k6) không phụ thuộc ngôn ngữ nên dùng đúng như yêu cầu.*

**Kỹ thuật thiết kế test case**
| Kỹ thuật | Áp dụng cho |
|---|---|
| Phân vùng tương đương (EP) | SKU, tên sản phẩm, định dạng và nội dung file CSV, vai trò |
| Giá trị biên (BVA) | Tồn và số lượng xuất (9, 10, 11); ngưỡng cảnh báo (`stock` = `min_stock`); lần đăng nhập sai thứ 4, 5, 6; ngưỡng 10.000.000 đồng; 3 và 4 tuần dữ liệu; số lần retry 2, 3, 4 |
| Bảng quyết định | Vai trò × chức năng × trạng thái đơn (duyệt, từ chối, nhận hàng); loại lỗi Gemini × còn lượt retry |
| Chuyển trạng thái | Trạng thái đơn nhập và trạng thái job |
| Độ phủ nhánh (white-box) | Hàm dự báo, hàm tính số nên nhập, hàm kiểm tra ngưỡng, worker xử lý lỗi |

**Quy tắc môi trường Mock và Gemini thật**
- Unit, Integration, API tự động và test tải: dùng Mock Gemini (có thể ép trả 429, 500, timeout).
- Gemini thật: chỉ cho một số ca smoke và demo (gọi thành công, key sai, phản hồi sai định dạng).
- Mỗi test case ghi cột **Môi trường** (Mock hoặc Thật). Key nằm trong `.env`, không đưa lên GitHub.

**Quản lý test case, RTM và bug:** test case trong `docs/test-cases.md` và bảng tính; RTM lập từ yêu cầu (đã có FR-09 đến FR-19 và NFR-06, 07), nối mã TC khi viết test case, cập nhật Pass/Fail sau mỗi đợt chạy; bug quản lý trên Jira.

## 5. Tiêu chí Pass/Fail
**Một test case Pass** khi kết quả thực tế khớp kết quả mong đợi (mã HTTP, nội dung, dữ liệu trong DB). Ngược lại là Fail.

**Mức độ lỗi (Severity)**
| Mức | Định nghĩa | Ví dụ |
|---|---|---|
| Critical | Chặn luồng chính, mất dữ liệu, sai phân quyền nghiêm trọng | Không đăng nhập được; job bị mất; Nhân viên duyệt được đơn |
| Major | Chức năng chính sai, có cách tránh | Xuất vượt tồn không bị chặn |
| Minor | Sai nhỏ, không ảnh hưởng nghiệp vụ | Thông báo lỗi sai chính tả |

**Điều kiện hoàn thành toàn đợt kiểm thử (đạt để khuyến nghị release)**
- 100% yêu cầu trong phạm vi có test case (RTM).
- Test case mức High: 100% đã chạy, tỷ lệ Pass từ 95% trở lên; tổng thể tỷ lệ Pass từ 90% trở lên.
- Không còn lỗi Critical mở; lỗi Major mở có phương án xử lý đã ghi nhận.
- Coverage từ 90% trở lên (loại trừ phải có lý do).
- Tải 10x: 0 job kẹt `pending` sau khi hàng đợi trống; p95 của `POST /jobs` dưới 1 giây; không mất message.

## 6. Tiêu chí tạm dừng và tiếp tục
**Tạm dừng khi:**
- Môi trường không khởi động được bằng `docker compose up` quá 30 phút.
- Có lỗi Critical chặn luồng đăng nhập hoặc luồng dự báo, làm trên 30% test case không chạy được.
- Tỷ lệ Fail trong đợt chạy vượt 40%.
- Mất kết nối RabbitMQ hoặc PostgreSQL kéo dài trong lúc chạy test tải.
- Phát hiện số liệu test không đáng tin (kết quả khác nhau giữa các lần chạy không giải thích được).

**Tiếp tục khi:** lỗi chặn đã được sửa, merge vào `main`, chạy lại smoke test (đăng nhập, gửi một job, đọc kết quả) đều Pass.

## 7. Sản phẩm bàn giao
Test Plan này; RTM; bộ test case (có cột Môi trường); mã test tự động trong `tests/`; báo cáo coverage HTML; kịch bản và báo cáo k6; báo cáo Newman; bug report trên Jira (ID, tiêu đề, module, môi trường, bước tái hiện, kết quả thực tế và mong đợi, Severity/Priority, ảnh/log, trạng thái); Test Summary Report; bằng chứng gốc trong `docs/test-evidence/`.

## 8. Môi trường kiểm thử
| Thành phần | Cấu hình |
|---|---|
| Chạy | `docker compose up` (API, Worker, RabbitMQ 3.13, PostgreSQL, Mock Gemini) |
| Ngôn ngữ | Python 3.x, FastAPI |
| Trình duyệt E2E | Chrome bản mới nhất |
| Dữ liệu test | Tài khoản có sẵn (1 Quản lý, 1 Nhân viên, 1 tài khoản dành riêng thử khóa); SKU mẫu; file CSV hợp lệ và các file lỗi |
| Reset dữ liệu | Xóa dữ liệu trước mỗi đợt chạy tải (`TRUNCATE`) và ghi lại |
| Bản chạy cuối | Ghi mã commit và ngày giờ vào mỗi báo cáo |

## 9. Trách nhiệm
| Người | Trách nhiệm |
|---|---|
| Dung (trưởng nhóm) | Test Plan, RTM, thiết kế test case, bug report, Test Summary Report, API test cho một số chức năng |
| Bảo | Unit, Integration cho xác thực, sản phẩm, kho, đơn nhập, worker |
| Đại | Unit cho hàm dự báo, tải CSV, tích hợp Gemini |
| Chấn | Integration cho API; kiểm tra giao diện theo contract |
| Đoàn | Khung `tests/` và `make test`, API test, E2E, k6, CI, bằng chứng |
| Cả nhóm | Mỗi người viết tối thiểu 5 test tự động, giải thích được khi vấn đáp |

## 10. Lịch trình
| Giai đoạn | Công việc |
|---|---|
| 1. Chuẩn bị | Test Plan, test case, RTM, dựng khung test, hàm cốt lõi có unit test |
| 2. Thực thi | Viết test cùng lúc phát triển; chạy Unit, Integration, API |
| 3. Hoàn thiện | E2E, test tải, sửa lỗi, Test Summary Report |
| 4. Báo cáo | Trình bày và demo |

Mỗi giai đoạn bắt đầu khi giai đoạn trước đạt tiêu chí ở mục 5 và mục 6. Mốc ngày cụ thể quản lý trên Jira (sprint cuối kỳ).

## 11. Rủi ro và phương án
| # | Rủi ro | Phương án |
|---|---|---|
| R1 | Thời gian ngắn | Ưu tiên chức năng mức Cao; chức năng mức Trung bình làm sau |
| R2 | Coverage dưới 90% | Đo từ sớm; phần loại trừ khỏi báo cáo phải có lý do |
| R3 | Gemini thật bị giới hạn lượt, phản hồi không ổn định | Dùng Mock cho test tự động và tải; Gemini thật chỉ cho smoke và demo |
| R4 | Khe hở giữa lưu DB và đẩy RabbitMQ, chỉ kiểm thử một phần | Ghi nhận là rủi ro còn lại trong báo cáo |
| R5 | Dịch vụ miễn phí (Render, Supabase) gián đoạn lúc demo | Đánh thức dịch vụ trước giờ báo cáo; chuẩn bị demo chạy local |
