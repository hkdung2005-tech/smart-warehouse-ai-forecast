# API Contract - Giai đoạn 2

Ticket: SCRUM-42. 

Base URL (chạy local): `http://localhost:8000`
Định dạng: JSON, UTF-8, trừ `POST /sales/upload` (multipart/form-data).
Xác thực: mọi API (trừ `/auth/login` và `/health`) cần header `Authorization: Bearer <token>`.
Các endpoint giai đoạn 1 (`POST /jobs`, `GET /jobs/{job_id}`, `GET /health`) giữ nguyên theo `api-contract.md`.

## 1. Quy ước chung

**Vai trò:** `QUAN_LY`, `NHAN_VIEN`.

**Mã lỗi dùng chung:**
| Mã | Khi nào |
|---|---|
| 400 | Body không phải JSON hợp lệ |
| 401 | Chưa đăng nhập, token sai hoặc hết hạn, sai tài khoản hoặc mật khẩu |
| 403 | Đã đăng nhập nhưng sai vai |
| 404 | Không tìm thấy đối tượng (sản phẩm, đơn, job) |
| 409 | Vi phạm quy tắc nghiệp vụ (trùng SKU, xuất quá tồn, sai trạng thái, xóa sản phẩm đã có phiếu) |
| 422 | Dữ liệu sai kiểu, thiếu trường, giá trị ngoài miền cho phép |
| 423 | Tài khoản đang bị khóa |
| 500 / 503 | Lỗi hệ thống / dịch vụ phụ thuộc không khả dụng (RabbitMQ, PostgreSQL) |

**Định dạng lỗi:** `{"detail": "<mô tả ngắn>"}`

**Trạng thái đơn nhập:** `CHO_DUYET` → `DA_DUYET` → `DA_NHAP`; hoặc `CHO_DUYET` → `TU_CHOI`. Không nhảy cóc, không đi ngược.

**Quy tắc tính:**
- Dự báo tuần tới = làm tròn lên của trung bình số lượng bán 4 tuần gần nhất (cần tối thiểu 4 tuần dữ liệu).
- Số nên nhập = `max(0, dự báo + min_stock − stock)`.
- Giá trị đơn = `quantity × unit_price`. Từ 10.000.000 đồng trở lên thì `CHO_DUYET`, dưới thì tự động `DA_DUYET`.
- Khóa tài khoản: sai liên tiếp 5 lần thì khóa 15 phút.
- Cảnh báo: `stock <= min_stock`.

## 2. Bảng endpoint

| # | Method + Path | Vai được gọi | Mục đích |
|---|---|---|---|
| 1 | `POST /auth/login` | Không cần đăng nhập | Đăng nhập |
| 2 | `POST /products` | QUAN_LY, NHAN_VIEN | Thêm sản phẩm |
| 3 | `GET /products` | QUAN_LY, NHAN_VIEN | Danh sách, tìm theo `?q=` |
| 4 | `GET /products/{sku}` | QUAN_LY, NHAN_VIEN | Xem một sản phẩm |
| 5 | `PUT /products/{sku}` | QUAN_LY, NHAN_VIEN | Sửa sản phẩm (không đổi SKU, không sửa trực tiếp `stock`) |
| 6 | `DELETE /products/{sku}` | QUAN_LY | Xóa sản phẩm |
| 7 | `POST /stock/in` | QUAN_LY, NHAN_VIEN | Phiếu nhập |
| 8 | `POST /stock/out` | QUAN_LY, NHAN_VIEN | Phiếu xuất |
| 9 | `POST /sales/upload` | QUAN_LY | Tải CSV bán hàng |
| 10 | `POST /forecasts` | QUAN_LY | Gửi yêu cầu dự báo |
| 11 | `GET /forecasts/{job_id}` | QUAN_LY | Xem trạng thái, kết quả dự báo |
| 12 | `POST /purchase-orders` | QUAN_LY, NHAN_VIEN | Tạo đơn nhập (đề xuất) |
| 13 | `GET /purchase-orders` | QUAN_LY, NHAN_VIEN | Danh sách đơn, lọc `?status=` |
| 14 | `POST /purchase-orders/{id}/approve` | QUAN_LY | Duyệt đơn |
| 15 | `POST /purchase-orders/{id}/reject` | QUAN_LY | Từ chối đơn |
| 16 | `POST /purchase-orders/{id}/receive` | QUAN_LY, NHAN_VIEN | Xác nhận nhập hàng, tăng tồn |
| 17 | `GET /alerts` | QUAN_LY, NHAN_VIEN | Sản phẩm sắp hết |
| 18 | `GET /audit-logs` | QUAN_LY | Nhật ký thao tác |

## 3. Chi tiết từng endpoint

### 3.1 `POST /auth/login`
Request: `{"username": "manager1", "password": "***"}`

| Kết quả | Mã | Body |
|---|---|---|
| Đúng | 200 | `{"token": "<jwt, hết hạn sau 8 giờ>", "role": "QUAN_LY"}` |
| Sai tài khoản hoặc mật khẩu | 401 | `{"detail": "Invalid credentials"}` (không phân biệt hai trường hợp) |
| Tài khoản đang khóa | 423 | `{"detail": "Account locked"}` |
| Thiếu trường, sai kiểu | 422 | |

Sai lần thứ 5 liên tiếp: trả 401 và khóa tài khoản từ lần gọi sau. Đăng nhập đúng thì đặt lại bộ đếm.

### 3.2 `POST /products`
Request: `{"sku": "SKU-001", "name": "Gạo ST25", "stock": 10, "min_stock": 5, "unit_price": 25000}`
Điều kiện: `sku` không rỗng, tối đa 30 ký tự; `name` không rỗng, tối đa 100 ký tự; `stock`, `min_stock` số nguyên >= 0; `unit_price` số nguyên > 0.

| Kết quả | Mã |
|---|---|
| Thành công, trả sản phẩm vừa tạo | 201 |
| Vi phạm điều kiện trên | 422 |
| SKU đã tồn tại | 409 |
| Chưa đăng nhập | 401 |

### 3.3 `GET /products`, `GET /products/{sku}`
Thành công 200: danh sách đầy đủ, không phân trang, `[{"sku","name","stock","min_stock","unit_price"}]` (lọc bằng `?q=` theo SKU hoặc tên, không phân biệt hoa thường), hoặc một sản phẩm. SKU không có: 404. Chưa đăng nhập: 401.

### 3.4 `PUT /products/{sku}`
Request: `{"name", "min_stock", "unit_price"}` (các trường điều kiện như 3.2).
Thành công 200; không thấy SKU 404; sai dữ liệu 422; 401.

### 3.5 `DELETE /products/{sku}` (chỉ Quản lý)

| Kết quả | Mã |
|---|---|
| Xóa thành công, chưa có phiếu nào | 204 |
| Sản phẩm đã có phiếu nhập hoặc xuất | 409 |
| Không thấy SKU | 404 |
| Nhân viên kho gọi | 403 |
| Chưa đăng nhập | 401 |

### 3.6 `POST /stock/in`, `POST /stock/out`
Request: `{"sku": "SKU-001", "quantity": 5}` (`quantity` là số nguyên > 0).

| Kết quả | Mã |
|---|---|
| Thành công, trả `{"sku","stock"}` mới | 201 |
| `quantity` <= 0 hoặc sai kiểu | 422 |
| SKU không tồn tại | 404 |
| `/stock/out` mà `quantity > stock` (xuất đúng bằng `stock` vẫn được) | 409 |
| 401 | Chưa đăng nhập |

### 3.7 `POST /sales/upload` (chỉ Quản lý)
Request: `multipart/form-data`, trường `file` là `.csv`. Header bắt buộc: `sku,date,quantity`. `date` dạng `YYYY-MM-DD`; `quantity` số nguyên >= 0; `sku` phải tồn tại.

| Kết quả | Mã | Body |
|---|---|---|
| Đúng | 201 | `{"rows_imported": 120}` |
| Không phải .csv, file rỗng, thiếu cột | 422 | |
| Có dòng sai | 422 | `{"detail": "Invalid rows", "rows": [3, 17]}`, cả file không được lưu |
| Nhân viên gọi | 403 | |

### 3.8 `POST /forecasts` và `GET /forecasts/{job_id}` (chỉ Quản lý)
`POST` request: `{"sku": "SKU-001"}`

| Kết quả | Mã |
|---|---|
| Nhận yêu cầu, trả `{"job_id","status":"pending"}` | 202 |
| Dưới 4 tuần dữ liệu | 422 `{"detail": "Insufficient data"}` |
| SKU không tồn tại | 404 |
| RabbitMQ không khả dụng | 503 |

`GET` thành công 200: `{"job_id","status","result":{"sku","forecast_qty","suggested_qty","explanation"},"error_message"}`. `explanation` là câu diễn giải do Gemini viết, có thể `null`; hai con số do hàm tính toán, không do Gemini. `status` theo `api-contract.md` mục 2. `job_id` không có: 404.

### 3.9 `POST /purchase-orders`
Request: `{"sku": "SKU-001", "quantity": 80}` (`quantity` số nguyên > 0; giao diện điền sẵn từ `suggested_qty`).

| Kết quả | Mã | Body |
|---|---|---|
| Giá trị đơn >= 10.000.000 | 201 | `{"id","status":"CHO_DUYET","total_value"}` |
| Giá trị đơn < 10.000.000 | 201 | `{"id","status":"DA_DUYET","total_value"}` |
| Sai dữ liệu | 422 | |
| SKU không tồn tại | 404 | |

### 3.10 `POST /purchase-orders/{id}/approve`, `/reject` (chỉ Quản lý)

| Kết quả | Mã |
|---|---|
| Từ `CHO_DUYET` sang `DA_DUYET` hoặc `TU_CHOI` | 200 |
| Đơn không ở `CHO_DUYET` | 409 |
| Không thấy đơn | 404 |
| Nhân viên gọi | 403 |

### 3.11 `POST /purchase-orders/{id}/receive`

| Kết quả | Mã |
|---|---|
| Đơn `DA_DUYET` sang `DA_NHAP`, tồn tăng đúng `quantity` | 200 |
| Đơn ở trạng thái khác `DA_DUYET` | 409 |
| Không thấy đơn | 404 |

### 3.12 `GET /alerts`
200: `[{"sku","name","stock","min_stock"}]` của các sản phẩm có `stock <= min_stock`.

### 3.13 `GET /audit-logs` (chỉ Quản lý)
200: `[{"id","user","action","target","created_at"}]`, mới nhất trước. Nhân viên gọi: 403. Không có endpoint sửa hoặc xóa log (gọi `PUT` hoặc `DELETE` trả 405).

## 4. Cần ghi audit log
Thêm, sửa, xóa sản phẩm; phiếu nhập, phiếu xuất; tạo, duyệt, từ chối, nhận đơn nhập; đăng nhập bị khóa.

## 5. Các điểm đã chốt
1. **Phân trang:** không phân trang `GET /products` ở bản này (dữ liệu demo vài trăm sản phẩm), trả toàn bộ danh sách. Nếu cần thì làm ở project tháng 1.
2. **Token:** JWT, hết hạn sau 8 giờ. Token hết hạn hoặc sai chữ ký trả 401.
3. **Cấu hình trong `.env`** (có giá trị mặc định, ghi vào `.env.example`):

| Biến | Mặc định | Dùng cho |
|---|---|---|
| `APPROVAL_THRESHOLD` | 10000000 | Ngưỡng giá trị đơn cần Quản lý duyệt |
| `FORECAST_MIN_WEEKS` | 4 | Số tuần dữ liệu tối thiểu và số tuần lấy trung bình |
| `LOGIN_MAX_ATTEMPTS` | 5 | Số lần sai liên tiếp trước khi khóa |
| `LOGIN_LOCK_MINUTES` | 15 | Thời gian khóa |
| `JWT_EXPIRE_HOURS` | 8 | Thời hạn token |

Lý do đưa vào cấu hình: khi test có thể đặt giá trị nhỏ (ví dụ khóa 1 phút) để không phải chờ 15 phút. Test chính thức vẫn chạy với giá trị mặc định ở bảng trên.
