# Tài liệu Test Case - Giai đoạn 2 (cuối kỳ)

Smart Warehouse - AI Forecast (hệ thống kho có đăng nhập, phân quyền, dự báo và duyệt đơn nhập)

- **Mã ticket:** SCRUM-44
- **Căn cứ:** `user-stories-phase2.md` (US-07 đến US-17, FR-09 đến FR-19, NFR-06, NFR-07), `api-contract-phase2.md` (bản 2.2), `test-plan.md`
- **Tài liệu liên quan:** `rtm-phase2.md` (ma trận truy vết), `test-cases.md` (26 test case giữa kỳ, chạy hồi quy ở mục 4)


## 1. Quy ước

- **Kỹ thuật:** EP = phân vùng tương đương; BVA = giá trị biên; DT = bảng quyết định; ST = chuyển trạng thái; NEG = ca tiêu cực; WB = hộp trắng (độ phủ nhánh); E2E = kịch bản người dùng; PERF = hiệu năng.
- **Loại:** Unit, IT (tích hợp, dùng Testcontainers), API (Postman/Newman hoặc pytest + httpx), E2E (Playwright), Perf (k6).
- **Môi trường:** *Mock* = dùng Mock Gemini; *Thật* = gọi Gemini thật (chỉ vài ca smoke).
- **Mức ưu tiên:** High = chức năng cốt lõi hoặc biên quan trọng; Medium = quan trọng; Low = mở rộng.
- **Dữ liệu mẫu:** sản phẩm `SKU-001` (tồn 10, `min_stock` 5, `unit_price` 25.000); tài khoản `manager1`, `staff1`, `locktest`; ngưỡng duyệt đơn 10.000.000 đồng (xem `.env`).
- Mã lỗi và dữ liệu mong đợi lấy từ `api-contract-phase2.md` bản 2.2. Chưa chạy: kết quả và ngày chạy ghi vào `rtm-phase2.md` sau mỗi đợt chạy (giai đoạn 5 của RTM), kèm bằng chứng trong `docs/test-evidence/`.

## 2. Thiết kế test case

### 2.0 Các kỹ thuật đã áp dụng

#### Phân vùng tương đương (EP) và giá trị biên (BVA)

| Trường | Vùng hợp lệ | Vùng không hợp lệ | Giá trị biên kiểm thử | Test case |
|---|---|---|---|---|
| `sku` | 1 đến 30 ký tự, chưa tồn tại | Rỗng; 31 ký tự trở lên; trùng | 0, 1, 30, 31 ký tự | TC-PRD-02 đến 05 |
| `name` | 1 đến 100 ký tự | Rỗng; 101 ký tự trở lên | 0, 1, 100, 101 ký tự | TC-PRD-06 đến 08 |
| `stock` | Số nguyên từ 0 | Âm; số thực; chữ | -1, 0, 1 | TC-PRD-09, 10, 14 |
| `unit_price` | Số nguyên từ 1 | 0; âm; chữ | 0, 1 | TC-PRD-12, 13 |
| `quantity` (phiếu kho) | Số nguyên từ 1 đến tồn (khi xuất) | 0; âm; lớn hơn tồn | tồn 10: xuất 9, 10, 11; số lượng 0, -1 | TC-STK-01 đến 06 |
| `quantity` (CSV) | Số nguyên từ 0 | Âm; chữ | -1, 0 | TC-CSV-07 đến 09 |
| File CSV | `.csv`, đủ 3 cột đúng tên, mọi dòng hợp lệ | Sai đuôi; rỗng; thiếu cột; sai tên cột; dòng sai | File hợp lệ, từng loại lỗi | TC-CSV-01 đến 12 |
| Lần sai mật khẩu | 1 đến 4 lần | 5 lần trở lên | 4, 5, 6 | TC-AUTH-10 đến 12 |
| Số tuần dữ liệu bán | 4 tuần trở lên | 0 đến 3 tuần | 0, 3, 4, 5 tuần | TC-FC-01 đến 03, 06, 11 |
| Giá trị đơn nhập | Dưới 10.000.000 (tự duyệt); từ 10.000.000 (chờ duyệt) | Số lượng không dương | 399, 400, 401 đơn vị (giá 25.000) | TC-PO-01 đến 04 |
| Tồn so với ngưỡng cảnh báo | Tồn lớn hơn `min_stock` | Tồn nhỏ hơn hoặc bằng `min_stock` | `min_stock` 5: tồn 6, 5, 4, 0 | TC-ALR-01 đến 04 |
| Vai trò | `QUAN_LY`, `NHAN_VIEN` | Không token; token sai; token hết hạn | 3 loại token lỗi | TC-AUTH-07 đến 09, TC-PERM-08 |

#### Bảng quyết định DT-01: phân quyền (FR-19)

Điều kiện: vai trò (Quản lý / Nhân viên / Chưa đăng nhập). Hành động: gọi từng nhóm API.

| API | Chưa đăng nhập | Nhân viên | Quản lý | Test case |
|---|---|---|---|---|
| Thêm, sửa, xem sản phẩm; nhập, xuất kho; tạo đơn nhập; xem cảnh báo | 401 | Được | Được | TC-PERM-06, 07, 08 |
| Xóa sản phẩm | 401 | 403 | Được | TC-PERM-01 |
| Tải CSV bán hàng | 401 | 403 | Được | TC-PERM-02, TC-CSV-12 |
| Gửi yêu cầu dự báo | 401 | 403 | Được | TC-PERM-03 |
| Duyệt, từ chối đơn | 401 | 403 | Được | TC-PERM-04, TC-PO-10 |
| Xem audit log | 401 | 403 | Được | TC-PERM-05, TC-AUD-04 |

#### Bảng quyết định DT-02: duyệt và từ chối đơn (FR-16)

Điều kiện: vai trò, trạng thái đơn. Hành động: duyệt hoặc từ chối.

| Vai trò | Trạng thái đơn | Duyệt | Từ chối | Test case |
|---|---|---|---|---|
| Quản lý | CHO_DUYET | 200, thành DA_DUYET | 200, thành TU_CHOI | TC-PO-06, 11 |
| Quản lý | DA_DUYET | 409 | 409 | TC-PO-07, 12 |
| Quản lý | TU_CHOI | 409 | 409 | TC-PO-08 |
| Quản lý | DA_NHAP | 409 | 409 | TC-PO-09 |
| Nhân viên | Mọi trạng thái | 403 | 403 | TC-PO-10 |
| Quản lý | Đơn không tồn tại | 404 | 404 | TC-PO-13 |

#### Bảng quyết định DT-03: tạo đơn nhập (FR-15, FR-16)

| Số lượng hợp lệ (> 0) | SKU tồn tại | Giá trị đơn từ ngưỡng | Kết quả | Test case |
|---|---|---|---|---|
| Có | Có | Không | 201, DA_DUYET | TC-PO-01 |
| Có | Có | Có | 201, CHO_DUYET | TC-PO-02, 03 |
| Không | Bất kỳ | Bất kỳ | 422 | TC-PO-04 |
| Có | Không | Bất kỳ | 404 | TC-PO-05 |

#### Chuyển trạng thái đơn nhập (ST)

Hợp lệ: CHO_DUYET → DA_DUYET → DA_NHAP; CHO_DUYET → TU_CHOI; đơn dưới ngưỡng tạo ở DA_DUYET. Không hợp lệ (đều trả 409 và giữ nguyên): duyệt hoặc từ chối đơn không ở CHO_DUYET (TC-PO-07 đến 09, 12); nhận hàng đơn không ở DA_DUYET (TC-PO-15 đến 17). Hợp lệ được kiểm tra ở TC-PO-06, 11, 14, 19.

#### Độ phủ nhánh (hộp trắng, Branch Coverage)

Các hàm sau được kiểm thử bằng unit test để phủ **mọi nhánh** (tên hàm cụ thể do Bảo và Đại đặt, nhánh theo đặc tả):

| Hàm | Nhánh cần phủ | Test case |
|---|---|---|
| Kiểm tra khóa tài khoản | Đang khóa và chưa hết hạn; đã hết hạn thì mở khóa; sai nhưng chưa tới ngưỡng; sai và tới ngưỡng thì khóa; đúng thì đặt lại bộ đếm | TC-AUTH-12, 13, 03/10, 11, 14 |
| `forecast_next_week` | Danh sách rỗng hoặc thiếu tuần; đủ tuần; có tuần thừa; trung bình lẻ và chẵn | TC-FC-01, 06, 02, 03, 04 |
| `suggested_qty` | Kết quả dương; kết quả âm thì về 0; kết quả đúng bằng 0 | TC-FC-07, 08, 09 |
| Kiểm tra xuất kho | Số lượng không dương; lớn hơn tồn; hợp lệ; xuất đúng bằng tồn | TC-STK-04, 05, 03, 01, 02 |
| Phân loại đơn theo giá trị | Dưới ngưỡng; bằng hoặc trên ngưỡng | TC-PO-01, 02, 03 |
| Kiểm tra chuyển trạng thái đơn | Từng cặp (trạng thái hiện tại, hành động) hợp lệ và không hợp lệ | TC-PO-06 đến 09, 11, 12, 14 đến 17 |
| Lọc cảnh báo | Tồn lớn hơn ngưỡng; bằng hoặc nhỏ hơn | TC-ALR-01 đến 04 |
| Kiểm tra file CSV | Sai đuôi; rỗng; thiếu cột; sai header; ngày sai; số lượng sai; SKU không có; hợp lệ | TC-CSV-02 đến 10, 01 |
| Phân tích phản hồi Gemini | Thành công; lỗi tạm thời (429, 5xx); lỗi vĩnh viễn (key sai); phản hồi rỗng | TC-FC-19, 17, 16, 18 |

## 3. Danh sách test case

Tổng cộng **132 test case** mới.

### 2.1 Đăng nhập, token và khóa tài khoản (US-07, US-08)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-AUTH-01 | FR-09 | Đăng nhập đúng (Quản lý) | EP | `POST /auth/login` với `manager1` và mật khẩu đúng | 200; có `token`; `role` = QUAN_LY | High | API | Mock |
| TC-AUTH-02 | FR-09 | Đăng nhập đúng (Nhân viên) | EP | `POST /auth/login` với `staff1` và mật khẩu đúng | 200; có `token`; `role` = NHAN_VIEN | High | API | Mock |
| TC-AUTH-03 | FR-09 | Sai mật khẩu | EP | `manager1` + mật khẩu sai | 401, `Invalid credentials` | High | API | Mock |
| TC-AUTH-04 | FR-09 | Tài khoản không tồn tại | EP | Tài khoản `ghost` + mật khẩu bất kỳ | 401, thông báo **giống hệt** TC-AUTH-03 (không lộ tài khoản có tồn tại hay không) | High | API | Mock |
| TC-AUTH-05 | FR-09 | Thiếu trường | EP | Body thiếu `password`; body `{}` | 422 cho cả hai | Medium | API | Mock |
| TC-AUTH-06 | FR-09 | Body không phải JSON | NEG | Gửi chuỗi `abc` | 400 | Low | API | Mock |
| TC-AUTH-07 | FR-09, FR-19 | Gọi API không có token | NEG | `GET /products` không header `Authorization` | 401 | High | API | Mock |
| TC-AUTH-08 | FR-19 | Token sai chữ ký | NEG | `Bearer` + token đã sửa 1 ký tự | 401 | High | API | Mock |
| TC-AUTH-09 | FR-19 | Token hết hạn | NEG | Đặt `JWT_EXPIRE_HOURS` rất nhỏ, chờ quá hạn, gọi `GET /products` | 401 | Medium | API | Mock |
| TC-AUTH-10 | FR-10 | Sai 4 lần, chưa khóa (biên dưới) | BVA | Tài khoản `locktest` sai 4 lần liên tiếp, rồi đăng nhập đúng | 4 lần đầu 401; lần đúng: 200 | High | API | Mock |
| TC-AUTH-11 | FR-10 | Sai lần thứ 5 thì khóa (tại biên) | BVA | Tài khoản `locktest` sai 5 lần liên tiếp | Lần 5 trả 401; tài khoản chuyển sang khóa; audit log có sự kiện khóa | High | API | Mock |
| TC-AUTH-12 | FR-10 | Đang khóa: mật khẩu đúng vẫn bị từ chối (trên biên) | BVA | Sau TC-AUTH-11, đăng nhập với mật khẩu **đúng** | 423, `Account locked` | High | API | Mock |
| TC-AUTH-13 | FR-10 | Hết thời gian khóa | BVA | `LOGIN_LOCK_MINUTES=1`; khóa tài khoản, chờ 61 giây, đăng nhập đúng | 200; bộ đếm sai về 0 | Medium | API | Mock |
| TC-AUTH-14 | FR-10 | Đăng nhập đúng thì đặt lại bộ đếm | ST | Sai 3 lần, đăng nhập đúng 1 lần, sai thêm 1 lần | Không bị khóa (bộ đếm đếm lại từ 1) | Medium | API | Mock |
| TC-AUTH-15 | FR-10 | Khóa chỉ áp dụng cho đúng tài khoản | EP | `locktest` đang khóa; `staff1` đăng nhập đúng | `staff1` 200 | Medium | API | Mock |

### 2.2 Phân quyền theo vai (US-07; bảng quyết định DT-01)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-PERM-01 | FR-19 | Nhân viên xóa sản phẩm | DT | Token `staff1`, `DELETE /products/{sku}` | 403; sản phẩm còn nguyên | High | API | Mock |
| TC-PERM-02 | FR-19 | Nhân viên tải CSV bán hàng | DT | Token `staff1`, `POST /sales/upload` | 403; không có dòng mới | High | API | Mock |
| TC-PERM-03 | FR-19 | Nhân viên gửi yêu cầu dự báo | DT | Token `staff1`, `POST /forecasts` | 403; không tạo job | High | API | Mock |
| TC-PERM-04 | FR-19 | Nhân viên duyệt và từ chối đơn | DT | Token `staff1`, `POST /purchase-orders/{id}/approve` và `/reject` | 403; trạng thái đơn không đổi | High | API | Mock |
| TC-PERM-05 | FR-19 | Nhân viên xem audit log | DT | Token `staff1`, `GET /audit-logs` | 403 | High | API | Mock |
| TC-PERM-06 | FR-19 | Nhân viên dùng chức năng của vai mình | DT | Token `staff1`: thêm sản phẩm, `POST /stock/in`, tạo đơn nhập | 201 cho cả ba | High | API | Mock |
| TC-PERM-07 | FR-19 | Quản lý dùng được mọi chức năng | DT | Token `manager1` gọi lần lượt các endpoint của cả hai vai | Không có 403 | High | API | Mock |
| TC-PERM-08 | FR-19 | Không token gọi mọi API cần đăng nhập | NEG | Gọi từng endpoint (trừ `/auth/login`, `/health`) không có token | 401 ở tất cả | High | API | Mock |
| TC-PERM-09 | FR-19 | Nhân viên sửa vai trong trình duyệt | NEG | Đăng nhập `staff1`, sửa `localStorage.authRole` thành QUAN_LY, gọi duyệt đơn | Giao diện có thể lộ nút nhưng API trả 403 (quyền thật nằm ở API) | High | E2E | Mock |

### 2.3 Quản lý sản phẩm (US-09)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-PRD-01 | FR-11 | Thêm sản phẩm hợp lệ | EP | `POST /products` `{sku:SKU-001, name:Gạo ST25, stock:10, min_stock:5, unit_price:25000}` | 201; trả sản phẩm vừa tạo | High | API | Mock |
| TC-PRD-02 | FR-11 | SKU đã tồn tại | EP | Thêm lại đúng `SKU-001` | 409; không thêm dòng mới | High | API | Mock |
| TC-PRD-03 | FR-11 | SKU rỗng | EP | `sku` = chuỗi rỗng | 422 | High | API | Mock |
| TC-PRD-04 | FR-11 | SKU đúng 30 ký tự (biên trên) | BVA | `sku` dài 30 ký tự | 201 | Medium | API | Mock |
| TC-PRD-05 | FR-11 | SKU 31 ký tự (trên biên) | BVA | `sku` dài 31 ký tự | 422 | Medium | API | Mock |
| TC-PRD-06 | FR-11 | Tên rỗng | EP | `name` = chuỗi rỗng | 422 | High | API | Mock |
| TC-PRD-07 | FR-11 | Tên đúng 100 ký tự | BVA | `name` dài 100 ký tự | 201 | Low | API | Mock |
| TC-PRD-08 | FR-11 | Tên 101 ký tự | BVA | `name` dài 101 ký tự | 422 | Low | API | Mock |
| TC-PRD-09 | FR-11 | Tồn bằng 0 (biên dưới) | BVA | `stock` = 0 | 201 | High | API | Mock |
| TC-PRD-10 | FR-11 | Tồn bằng -1 (dưới biên) | BVA | `stock` = -1 | 422; không lưu | High | API | Mock |
| TC-PRD-11 | FR-11 | Ngưỡng tối thiểu bằng -1 | BVA | `min_stock` = -1 | 422 | Medium | API | Mock |
| TC-PRD-12 | FR-11 | Đơn giá bằng 0 (dưới biên) | BVA | `unit_price` = 0 | 422 | High | API | Mock |
| TC-PRD-13 | FR-11 | Đơn giá bằng 1 (tại biên) | BVA | `unit_price` = 1 | 201 | Medium | API | Mock |
| TC-PRD-14 | FR-11 | Sai kiểu dữ liệu | EP | `stock` = `abc`; `stock` = 1.5; `unit_price` = `rẻ` | 422 cho cả ba | Medium | API | Mock |
| TC-PRD-15 | FR-11 | Xem danh sách | EP | `GET /products` | 200; mảng có đủ trường `sku, name, stock, min_stock, unit_price` | High | API | Mock |
| TC-PRD-16 | FR-11 | Tìm theo từ khóa, không phân biệt hoa thường | EP | `GET /products?q=GAO` | Chỉ trả sản phẩm có SKU hoặc tên chứa `gao` | Medium | API | Mock |
| TC-PRD-17 | FR-11 | Tìm không có kết quả | EP | `GET /products?q=zzzz` | 200 và mảng rỗng | Low | API | Mock |
| TC-PRD-18 | FR-11 | Xem SKU không tồn tại | EP | `GET /products/NOPE` | 404 | Medium | API | Mock |
| TC-PRD-19 | FR-11 | Sửa sản phẩm hợp lệ | EP | `PUT /products/SKU-001` đổi tên và giá | 200; `stock` không đổi | High | API | Mock |
| TC-PRD-20 | FR-11 | Sửa SKU không tồn tại hoặc dữ liệu sai | EP | `PUT /products/NOPE`; `PUT` với `unit_price` = 0 | 404; 422 | Medium | API | Mock |
| TC-PRD-21 | FR-11 | Quản lý xóa sản phẩm chưa có phiếu | EP | `manager1` xóa SKU chưa có phiếu nhập/xuất | 204; `GET` lại trả 404 | High | API | Mock |
| TC-PRD-22 | FR-11 | Xóa sản phẩm đã có phiếu | EP | `manager1` xóa SKU đã có phiếu nhập hoặc xuất | 409; sản phẩm còn | High | API | Mock |
| TC-PRD-23 | FR-11 | Xóa SKU không tồn tại | EP | `manager1` xóa `NOPE` | 404 | Low | API | Mock |

### 2.4 Nhập và xuất kho (US-10, US-11)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-STK-01 | FR-12 | Xuất ít hơn tồn 1 đơn vị | BVA | Tồn 10, `POST /stock/out` 9 | 201; tồn còn 1 | High | API | Mock |
| TC-STK-02 | FR-12 | Xuất đúng bằng tồn (tại biên) | BVA | Tồn 10, xuất 10 | 201; tồn còn 0 | High | API | Mock |
| TC-STK-03 | FR-12 | Xuất nhiều hơn tồn 1 đơn vị (trên biên) | BVA | Tồn 10, xuất 11 | 409; tồn vẫn 10; không có phiếu mới | High | API | Mock |
| TC-STK-04 | FR-12 | Xuất số lượng bằng 0 | BVA | `quantity` = 0 | 422 | High | API | Mock |
| TC-STK-05 | FR-12 | Xuất số lượng âm | BVA | `quantity` = -1 | 422 | High | API | Mock |
| TC-STK-06 | FR-12 | Số lượng sai kiểu | EP | `quantity` = 1.5; `quantity` = `abc` | 422 cho cả hai | Medium | API | Mock |
| TC-STK-07 | FR-12 | Nhập kho hợp lệ | EP | Tồn 10, `POST /stock/in` 5 | 201; tồn 15 | High | API | Mock |
| TC-STK-08 | FR-12 | Nhập số lượng 0 hoặc âm | BVA | `/stock/in` với 0 và -3 | 422; tồn không đổi | Medium | API | Mock |
| TC-STK-09 | FR-12 | SKU không tồn tại | EP | `/stock/in` và `/stock/out` với `NOPE` | 404 cho cả hai | Medium | API | Mock |
| TC-STK-10 | FR-12 | Lỗi khi ghi phiếu thì không đổi tồn | NEG | Ép lỗi khi ghi `stock_movements` (Testcontainers), gọi `/stock/out` 3 | Lỗi trả về; tồn **không** đổi (transaction hoàn tác) | High | IT | Mock |
| TC-STK-11 | FR-12 | Hai lệnh xuất cùng lúc | NEG | Tồn 10; hai yêu cầu `/stock/out` 7 gửi đồng thời | Một thành công, một 409; tồn = 3, không bao giờ âm | High | IT | Mock |

### 2.5 Tải dữ liệu bán hàng CSV (US-12)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-CSV-01 | FR-13 | File hợp lệ | EP | File `sku,date,quantity` 3 dòng đúng, tài khoản Quản lý | 201; `rows_imported` = 3 | High | API | Mock |
| TC-CSV-02 | FR-13 | Không phải file .csv | EP | Tải file `.txt` và `.xlsx` | 422 cho cả hai | High | API | Mock |
| TC-CSV-03 | FR-13 | File rỗng | EP | Tải file 0 byte | 422 | Medium | API | Mock |
| TC-CSV-04 | FR-13 | Thiếu cột bắt buộc | EP | File không có cột `quantity` | 422 | High | API | Mock |
| TC-CSV-05 | FR-13 | Header sai tên | EP | Cột `qty` thay vì `quantity` | 422 | Medium | API | Mock |
| TC-CSV-06 | FR-13 | Ngày sai định dạng | EP | Dòng có `16/12/2026` | 422; `rows` chứa số dòng lỗi | High | API | Mock |
| TC-CSV-07 | FR-13 | Số lượng âm (dưới biên) | BVA | Dòng có `quantity` = -1 | 422; `rows` chứa số dòng lỗi | High | API | Mock |
| TC-CSV-08 | FR-13 | Số lượng bằng 0 (biên) | BVA | Dòng có `quantity` = 0 | Hợp lệ; file được nhận | Medium | API | Mock |
| TC-CSV-09 | FR-13 | Số lượng không phải số | EP | Dòng có `quantity` = `abc` | 422; `rows` chứa số dòng lỗi | Medium | API | Mock |
| TC-CSV-10 | FR-13 | SKU không tồn tại | EP | Dòng có SKU chưa tạo | 422; `rows` chứa số dòng lỗi | High | API | Mock |
| TC-CSV-11 | FR-13 | Nhiều dòng lỗi: không lưu một phần | EP | File 20 dòng, lỗi ở dòng 3 và 17 | 422 với `rows` = [3, 17]; **không** có dòng nào được lưu vào DB | High | IT | Mock |
| TC-CSV-12 | FR-13, FR-19 | Nhân viên tải CSV | DT | Token `staff1` tải file hợp lệ | 403 | High | API | Mock |

### 2.6 Dự báo và đề xuất số lượng nhập (US-13, US-14)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-FC-01 | FR-14 | Thiếu dữ liệu: 3 tuần (dưới biên) | BVA | `forecast_next_week([100,120,110])` | Ném `InsufficientDataError` | High | Unit | Mock |
| TC-FC-02 | FR-14 | Đủ dữ liệu: 4 tuần (tại biên) | BVA | `forecast_next_week([100,120,110,130])` | 115 | High | Unit | Mock |
| TC-FC-03 | FR-14 | 5 tuần: chỉ lấy 4 tuần cuối | BVA | `forecast_next_week([50,100,120,110,130])` | 115 (bỏ tuần cũ nhất) | High | Unit | Mock |
| TC-FC-04 | FR-14 | Trung bình lẻ thì làm tròn lên | EP | `forecast_next_week([10,10,10,11])` | 11 (10,25 làm tròn lên) | High | Unit | Mock |
| TC-FC-05 | FR-14 | Toàn bộ bằng 0 | EP | `forecast_next_week([0,0,0,0])` | 0 | Medium | Unit | Mock |
| TC-FC-06 | FR-14 | Danh sách rỗng | BVA | `forecast_next_week([])` | Ném `InsufficientDataError` | Medium | Unit | Mock |
| TC-FC-07 | FR-15 | Số nên nhập khi thiếu hàng | EP | `suggested_qty(forecast=115, min_stock=5, stock=40)` | 80 | High | Unit | Mock |
| TC-FC-08 | FR-15 | Tồn lớn hơn nhu cầu | EP | `suggested_qty(115, 5, 200)` | 0 (không âm) | High | Unit | Mock |
| TC-FC-09 | FR-15 | Tồn đúng bằng nhu cầu (biên) | BVA | `suggested_qty(115, 5, 120)` | 0 | Medium | Unit | Mock |
| TC-FC-10 | FR-14 | Gửi yêu cầu dự báo hợp lệ | EP | Quản lý `POST /forecasts` cho SKU đủ 4 tuần dữ liệu | 202; có `job_id`; `status` = pending; job được đưa vào RabbitMQ | High | API | Mock |
| TC-FC-11 | FR-14 | SKU chưa đủ dữ liệu | BVA | SKU chỉ có 3 tuần dữ liệu bán | 422 `Insufficient data`; không tạo job | High | API | Mock |
| TC-FC-12 | FR-14 | SKU không tồn tại | EP | `POST /forecasts` với `NOPE` | 404 | Medium | API | Mock |
| TC-FC-13 | FR-14 | RabbitMQ không khả dụng | NEG | Tắt RabbitMQ, `POST /forecasts` | 503; không có job kẹt `pending` (hồi quy SCRUM-34) | High | IT | Mock |
| TC-FC-14 | FR-14, FR-15 | Job hoàn tất có kết quả | EP | Chờ job TC-FC-10 xong, `GET /forecasts/{job_id}` | 200; `status` = completed; `result` có `forecast_qty`, `suggested_qty`, `explanation` | High | IT | Mock |
| TC-FC-15 | FR-14 | Tra cứu job không tồn tại | EP | `GET /forecasts/{uuid ngẫu nhiên}` | 404 | Low | API | Mock |
| TC-FC-16 | FR-14 | Key Gemini sai | NEG | `GEMINI_API_KEY` sai, gửi yêu cầu dự báo | Job `failed`; **không** retry (lỗi vĩnh viễn) | High | IT | Thật |
| TC-FC-17 | FR-14 | Gemini lỗi 429 kéo dài | NEG | Mock trả 429 liên tục | Retry 3 lần (1s, 2s, 4s) rồi vào DLQ; job `failed` | High | IT | Mock |
| TC-FC-18 | FR-14 | Gemini trả phản hồi rỗng hoặc sai định dạng | NEG | Mock trả 200 với nội dung rỗng | Worker không sập; job có trạng thái cuối cùng, không kẹt `processing` | Medium | IT | Mock |
| TC-FC-19 | FR-14 | Gọi Gemini thật thành công | EP | Một lần gọi smoke với key hợp lệ | Job completed; `explanation` có nội dung; con số do hàm tính, không do Gemini | Medium | E2E | Thật |

### 2.7 Đề xuất nhập và duyệt đơn (US-14, US-15; bảng quyết định DT-02)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-PO-01 | FR-16 | Giá trị đơn dưới ngưỡng 1 bước | BVA | Đơn giá 25.000, tạo đơn 399 (9.975.000 đồng) | 201; `status` = DA_DUYET (tự duyệt) | High | API | Mock |
| TC-PO-02 | FR-16 | Giá trị đơn đúng bằng ngưỡng | BVA | Tạo đơn 400 (10.000.000 đồng) | 201; `status` = CHO_DUYET | High | API | Mock |
| TC-PO-03 | FR-16 | Giá trị đơn trên ngưỡng 1 bước | BVA | Tạo đơn 401 (10.025.000 đồng) | 201; `status` = CHO_DUYET | High | API | Mock |
| TC-PO-04 | FR-15 | Số lượng đơn bằng 0 hoặc âm | BVA | `POST /purchase-orders` với `quantity` = 0 và -5 | 422 | High | API | Mock |
| TC-PO-05 | FR-15 | Đơn cho SKU không tồn tại | EP | `sku` = `NOPE` | 404 | Medium | API | Mock |
| TC-PO-06 | FR-16 | Quản lý duyệt đơn chờ duyệt | DT | `manager1` duyệt đơn CHO_DUYET | 200; trạng thái DA_DUYET | High | API | Mock |
| TC-PO-07 | FR-16 | Duyệt đơn đã duyệt | DT | `manager1` duyệt đơn DA_DUYET | 409; trạng thái giữ nguyên | High | API | Mock |
| TC-PO-08 | FR-16 | Duyệt đơn đã từ chối | DT | `manager1` duyệt đơn TU_CHOI | 409 | High | API | Mock |
| TC-PO-09 | FR-16 | Duyệt đơn đã nhập | DT | `manager1` duyệt đơn DA_NHAP | 409 | Medium | API | Mock |
| TC-PO-10 | FR-16, FR-19 | Nhân viên duyệt đơn | DT | `staff1` duyệt đơn CHO_DUYET | 403; trạng thái giữ nguyên | High | API | Mock |
| TC-PO-11 | FR-16 | Quản lý từ chối đơn chờ duyệt | DT | `manager1` từ chối đơn CHO_DUYET | 200; trạng thái TU_CHOI | High | API | Mock |
| TC-PO-12 | FR-16 | Từ chối đơn đã duyệt | DT | `manager1` từ chối đơn DA_DUYET | 409 | Medium | API | Mock |
| TC-PO-13 | FR-16 | Duyệt đơn không tồn tại | EP | `approve` với id không có | 404 | Low | API | Mock |
| TC-PO-14 | FR-16 | Nhận hàng đơn đã duyệt | ST | `receive` đơn DA_DUYET số lượng 50, tồn đang 10 | 200; trạng thái DA_NHAP; tồn = 60 | High | API | Mock |
| TC-PO-15 | FR-16 | Nhận hàng đơn chưa duyệt | ST | `receive` đơn CHO_DUYET | 409; tồn không đổi | High | API | Mock |
| TC-PO-16 | FR-16 | Nhận hàng lần thứ hai | ST | `receive` lại đơn DA_NHAP | 409; tồn **không** tăng thêm | High | API | Mock |
| TC-PO-17 | FR-16 | Nhận hàng đơn bị từ chối | ST | `receive` đơn TU_CHOI | 409 | Medium | API | Mock |
| TC-PO-18 | FR-16 | Lọc danh sách theo trạng thái | EP | `GET /purchase-orders?status=CHO_DUYET` | Chỉ trả đơn CHO_DUYET | Low | API | Mock |
| TC-PO-19 | FR-14, FR-15, FR-16, FR-12 | Luồng đầy đủ dự báo đến nhập kho | ST | Tải CSV, dự báo, tạo đơn từ `suggested_qty`, duyệt, nhận hàng | Tồn tăng đúng `suggested_qty`; đơn DA_NHAP; sản phẩm rời danh sách cảnh báo nếu đủ tồn | High | IT | Mock |

### 2.8 Cảnh báo sắp hết hàng (US-16)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-ALR-01 | FR-17 | Tồn lớn hơn ngưỡng 1 đơn vị | BVA | `min_stock` = 5, tồn = 6, `GET /alerts` | Sản phẩm **không** có trong danh sách | High | API | Mock |
| TC-ALR-02 | FR-17 | Tồn bằng ngưỡng (tại biên) | BVA | Tồn = 5 | Sản phẩm có trong danh sách | High | API | Mock |
| TC-ALR-03 | FR-17 | Tồn dưới ngưỡng 1 đơn vị | BVA | Tồn = 4 | Có trong danh sách | Medium | API | Mock |
| TC-ALR-04 | FR-17 | Hết hàng | BVA | Tồn = 0 | Có trong danh sách | Medium | API | Mock |
| TC-ALR-05 | FR-17 | Nhập kho làm sản phẩm hết cảnh báo | ST | Tồn 4, nhập thêm 2 (thành 6), `GET /alerts` | Sản phẩm biến mất khỏi danh sách | Medium | API | Mock |

### 2.9 Nhật ký thao tác (US-17)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-AUD-01 | FR-18 | Thêm sản phẩm có ghi log | EP | Thêm sản phẩm, Quản lý `GET /audit-logs` | Có 1 log: người làm, hành động, đối tượng, `created_at` | Medium | API | Mock |
| TC-AUD-02 | FR-18 | Mỗi thao tác một log | EP | Xóa sản phẩm, xuất kho, duyệt đơn | Mỗi thao tác sinh đúng 1 log | Medium | API | Mock |
| TC-AUD-03 | FR-18 | Thứ tự mới nhất trước | EP | Quản lý xem log sau nhiều thao tác | Log mới nhất đứng đầu | Low | API | Mock |
| TC-AUD-04 | FR-18, FR-19 | Nhân viên xem log | DT | `staff1` `GET /audit-logs` | 403 | Medium | API | Mock |
| TC-AUD-05 | FR-18 | Không có thao tác sửa, xóa log | NEG | `PUT` và `DELETE /audit-logs/{id}` | 405 | Medium | API | Mock |
| TC-AUD-06 | FR-18, FR-10 | Đăng nhập bị khóa có log | EP | Sau TC-AUTH-11 xem log | Có sự kiện khóa tài khoản | Low | API | Mock |
| TC-AUD-07 | FR-18 | Thao tác thất bại không ghi log thay đổi | NEG | Xuất quá tồn (TC-STK-03) rồi xem log | Không có log xuất kho cho lần thất bại | Low | API | Mock |

### 2.10 Giao diện, kiểm thử E2E bằng Playwright

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-E2E-01 | FR-09 | Quản lý đăng nhập thấy đủ menu | E2E | Nhập `manager1`, bấm đăng nhập | Về trang sản phẩm; menu có 6 mục | High | E2E | Mock |
| TC-E2E-02 | FR-09, FR-19 | Nhân viên chỉ thấy menu của mình | E2E | Đăng nhập `staff1`; gõ thẳng `/orders` | Menu có 2 mục; bị chuyển về `/products` | High | E2E | Mock |
| TC-E2E-03 | FR-09, FR-10 | Lỗi đăng nhập hiện đúng | E2E | Sai mật khẩu; tài khoản `locktest` | Hiện `Invalid credentials`; hiện `Account locked` | High | E2E | Mock |
| TC-E2E-04 | FR-11 | Tạo sản phẩm và trùng SKU | E2E | Thêm sản phẩm; thêm lại cùng SKU | Sản phẩm hiện trong bảng; lần hai hiện lỗi 409 | High | E2E | Mock |
| TC-E2E-05 | FR-11, FR-19 | Chỉ Quản lý thấy nút xóa | E2E | So sánh bảng sản phẩm của hai vai | Chỉ Quản lý thấy nút xóa | Medium | E2E | Mock |
| TC-E2E-06 | FR-12 | Xuất kho vượt tồn | E2E | Xuất số lượng lớn hơn tồn | Hiện lỗi; tồn trên màn hình không đổi | High | E2E | Mock |
| TC-E2E-07 | FR-13 | Tải CSV có dòng lỗi | E2E | Chọn file lỗi dòng 3 và 17 | Hiện danh sách dòng lỗi | High | E2E | Mock |
| TC-E2E-08 | FR-14, FR-15, FR-16 | Luồng dự báo đến duyệt đơn | E2E | Dự báo, tạo đề xuất, duyệt, nhận hàng | Mỗi bước hiện đúng trạng thái; tồn tăng | High | E2E | Mock |

### 2.11 Hiệu năng và độ phủ mã nguồn (k6, pytest-cov)

| TC ID | Yêu cầu | Tên test case | Kỹ thuật | Dữ liệu và các bước | Kết quả mong đợi | Ưu tiên | Loại | Môi trường |
|---|---|---|---|---|---|---|---|---|
| TC-PRF-01 | NFR-07 | k6 mức 1x | PERF | 3 người dùng ảo, 60 giây, `POST /jobs` payload duy nhất | Báo cáo có median, p95, p99 và throughput (req/s); 0 lỗi 5xx | High | Perf | Mock |
| TC-PRF-02 | NFR-07, NFR-01 | k6 mức 10x | PERF | 30 người dùng ảo, 60 giây | Báo cáo có median, p95, p99, throughput; p95 dưới 1000 ms; mọi request thành công trả 202 | High | Perf | Mock |
| TC-PRF-03 | NFR-01, NFR-03 | Không mất job sau tải 10x | PERF | Sau TC-PRF-02 chờ hàng đợi về 0, đếm trạng thái job trong DB | Job `pending`, `processing`, `retrying` = 0; số job trong DB bằng số request trả 202 | High | Perf | Mock |
| TC-COV-01 | NFR-06 | Độ phủ mã nguồn từ 90% | WB | Chạy `make test`, mở `htmlcov/index.html` | Coverage của `api/`, `worker/`, `core/` từ 90% trở lên; phần loại trừ có ghi lý do | High | Unit | Mock |

## 4. Kiểm thử hồi quy giai đoạn 1

- Chạy lại toàn bộ 26 test case trong `test-cases.md` trên `main` sau khi mọi PR giai đoạn 2 đã merge (Đoàn, ticket SCRUM-61).
- Ba test case từng Fail phải có kết quả và bằng chứng mới: **TC-API-07** (SCRUM-34), **TC-NFR-01** (SCRUM-35), **TC-DLQ-03** (SCRUM-36). Chỉ ghi Pass khi có ảnh và log chạy thật, kèm ngày và mã commit.
- API tạo job `POST /jobs` và Worker giữ nguyên hành vi; TC-FC-13, 17 đã bao gồm hai kịch bản hồi quy quan trọng nhất (RabbitMQ sập, Gemini 429).

## 5. Lỗi và rủi ro chưa kiểm thử

- R-01: khe hở giữa lưu DB và đẩy RabbitMQ (kiểm thử một phần).
- Chất lượng nội dung Gemini và độ chính xác của dự báo không nằm trong phạm vi (xem `test-plan.md` mục 3).
