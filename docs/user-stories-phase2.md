# User Stories - Giai đoạn 2 (cuối kỳ)

Ticket: SCRUM-41. Người phụ trách: Dung.

Các giá trị cụ thể (ngưỡng, giới hạn, mã lỗi) lấy theo `api-contract-phase2.md`.

## 1. Vai trò
| Vai trò | Quyền chính |
|---|---|
| **Quản lý** (`QUAN_LY`) | Mọi quyền của Nhân viên; xóa sản phẩm; tải dữ liệu bán hàng; chạy dự báo; duyệt/từ chối đơn nhập; xem audit log |
| **Nhân viên kho** (`NHAN_VIEN`) | Xem, thêm, sửa sản phẩm; nhập/xuất kho; tạo đề xuất nhập; xác nhận nhập hàng |

## 2. Yêu cầu giai đoạn 2 (nối tiếp FR-01..08, NFR-01..05 của `SRS.md`)
| ID | Mô tả | Ưu tiên | Story |
|---|---|---|---|
| FR-09 | Đăng nhập bằng tài khoản có sẵn; mỗi tài khoản có một vai (Quản lý hoặc Nhân viên kho). | Cao | US-07 |
| FR-10 | Khóa tài khoản 15 phút sau 5 lần đăng nhập sai liên tiếp. | Trung bình | US-08 |
| FR-11 | Quản lý sản phẩm: thêm, sửa, xóa, xem, tìm theo SKU hoặc tên. | Cao | US-09 |
| FR-12 | Tạo phiếu nhập và phiếu xuất kho; tồn tự cập nhật; không xuất quá tồn. | Cao | US-10, US-11 |
| FR-13 | Tải file CSV dữ liệu bán hàng, kiểm tra định dạng và nội dung. | Cao | US-12 |
| FR-14 | Dự báo số lượng bán tuần tới cho một sản phẩm, xử lý bất đồng bộ qua RabbitMQ. | Cao | US-13 |
| FR-15 | Tạo đề xuất nhập hàng từ kết quả dự báo. | Cao | US-14 |
| FR-16 | Duyệt hoặc từ chối đơn nhập theo ngưỡng giá trị; chuyển trạng thái đơn đúng thứ tự. | Cao | US-15 |
| FR-17 | Cảnh báo sản phẩm có tồn nhỏ hơn hoặc bằng ngưỡng tối thiểu. | Trung bình | US-16 |
| FR-18 | Ghi audit log mọi thao tác thay đổi dữ liệu; chỉ Quản lý được xem, không ai được sửa hoặc xóa. | Trung bình | US-17 |
| FR-19 | Phân quyền theo vai cho mọi API (chưa đăng nhập 401, sai vai 403). | Cao | US-07, US-09 đến US-17 |
| NFR-06 | Độ phủ mã nguồn (coverage) từ 90% trở lên. | Cao | |
| NFR-07 | Có báo cáo response time (median, p95, p99) và throughput ở mức tải 1x và 10x bằng k6. | Cao | |

---

## US-07: Đăng nhập theo vai
Là một **người dùng**, tôi muốn đăng nhập bằng tài khoản của mình, để chỉ thấy và làm được những việc thuộc vai của tôi.

**AC:**
- **Given** tài khoản và mật khẩu đúng, **When** tôi đăng nhập, **Then** nhận được token và vai (`QUAN_LY` hoặc `NHAN_VIEN`).
- **Given** sai mật khẩu hoặc tài khoản không tồn tại, **When** tôi đăng nhập, **Then** bị từ chối (401) và thông báo không tiết lộ là sai tài khoản hay sai mật khẩu.
- **Given** chưa đăng nhập, **When** tôi gọi một API cần đăng nhập, **Then** bị từ chối (401).
- **Given** tôi là Nhân viên kho, **When** tôi gọi API chỉ dành cho Quản lý, **Then** bị từ chối (403) và dữ liệu không thay đổi.

## US-08: Khóa tài khoản khi đăng nhập sai nhiều lần
Là một **Quản lý**, tôi muốn tài khoản bị khóa tạm thời khi bị dò mật khẩu, để bảo vệ dữ liệu kho.

**AC:**
- **Given** một tài khoản đã đăng nhập sai 4 lần liên tiếp, **When** lần thứ 5 vẫn sai, **Then** tài khoản bị khóa 15 phút.
- **Given** tài khoản đang bị khóa, **When** tôi đăng nhập kể cả với mật khẩu đúng, **Then** bị từ chối (423).
- **Given** tài khoản đã bị khóa đủ 15 phút, **When** tôi đăng nhập đúng, **Then** đăng nhập thành công và bộ đếm sai được đặt lại về 0.
- **Given** tôi đã sai 3 lần rồi đăng nhập đúng, **When** đăng nhập lại và sai tiếp, **Then** bộ đếm đếm lại từ 1.

## US-09: Quản lý sản phẩm
Là một **nhân viên kho**, tôi muốn thêm, sửa, xem và tìm sản phẩm, để danh mục và tồn kho luôn chính xác. Là một **Quản lý**, tôi muốn xóa được sản phẩm không còn dùng.

**AC:**
- **Given** thông tin hợp lệ (SKU chưa tồn tại, tên không rỗng, tồn và ngưỡng tối thiểu là số nguyên từ 0 trở lên, đơn giá lớn hơn 0), **When** tôi thêm sản phẩm, **Then** sản phẩm được lưu (201).
- **Given** SKU đã tồn tại, **When** tôi thêm sản phẩm, **Then** bị từ chối (409).
- **Given** tồn kho âm, thiếu tên hoặc sai kiểu dữ liệu, **When** tôi thêm hoặc sửa, **Then** bị từ chối (422) và không có dòng nào được lưu.
- **Given** sản phẩm đã có phiếu nhập hoặc xuất, **When** Quản lý xóa, **Then** bị từ chối (409).
- **Given** sản phẩm chưa có phiếu nào, **When** Quản lý xóa, **Then** sản phẩm bị xóa (204).
- **Given** tôi là Nhân viên kho, **When** tôi xóa sản phẩm, **Then** bị từ chối (403).
- **Given** mã sản phẩm không tồn tại, **When** tôi xem hoặc sửa, **Then** nhận 404.

## US-10: Nhập kho
Là một **nhân viên kho**, tôi muốn tạo phiếu nhập, để tồn kho tăng đúng số hàng thực nhận.

**AC:**
- **Given** sản phẩm tồn 10, **When** tôi nhập 5, **Then** tồn là 15 và phiếu nhập được ghi lại.
- **Given** số lượng nhập bằng 0, âm hoặc không phải số nguyên, **When** tôi tạo phiếu, **Then** bị từ chối (422) và tồn không đổi.
- **Given** SKU không tồn tại, **When** tôi tạo phiếu, **Then** nhận 404.

## US-11: Xuất kho
Là một **nhân viên kho**, tôi muốn tạo phiếu xuất và bị chặn khi xuất quá tồn, để tồn kho không bao giờ âm.

**AC:**
- **Given** sản phẩm tồn 10, **When** tôi xuất 9, **Then** tồn còn 1.
- **Given** sản phẩm tồn 10, **When** tôi xuất đúng 10, **Then** thành công và tồn còn 0.
- **Given** sản phẩm tồn 10, **When** tôi xuất 11, **Then** bị từ chối (409) và tồn vẫn là 10.
- **Given** số lượng xuất bằng 0, âm hoặc không phải số nguyên, **When** tôi tạo phiếu, **Then** bị từ chối (422).

## US-12: Tải dữ liệu bán hàng
Là một **Quản lý**, tôi muốn tải file CSV lịch sử bán hàng lên, để hệ thống dùng làm dữ liệu dự báo.

**AC:**
- **Given** file `.csv` có đủ 3 cột `sku`, `date` (định dạng `YYYY-MM-DD`), `quantity` (số nguyên từ 0 trở lên) và mọi dòng hợp lệ, **When** tôi tải lên, **Then** dữ liệu được lưu và hệ thống cho biết số dòng đã nhận.
- **Given** file không phải `.csv`, file rỗng, hoặc thiếu cột bắt buộc, **When** tôi tải lên, **Then** bị từ chối (422) và không dòng nào được lưu.
- **Given** file có dòng sai (SKU không tồn tại, ngày sai định dạng, số lượng âm), **When** tôi tải lên, **Then** cả file bị từ chối (422) và thông báo nêu số thứ tự dòng lỗi.
- **Given** tôi là Nhân viên kho, **When** tôi tải file lên, **Then** bị từ chối (403).

## US-13: Dự báo số lượng bán
Là một **Quản lý**, tôi muốn yêu cầu dự báo cho một sản phẩm mà không phải chờ, để biết tuần tới có thể bán bao nhiêu.

**AC:**
- **Given** sản phẩm có dữ liệu bán của ít nhất 4 tuần gần nhất, **When** tôi gửi yêu cầu dự báo, **Then** nhận `job_id` ngay (202) và job được xử lý qua RabbitMQ.
- **Given** job hoàn tất, **When** tôi tra cứu, **Then** thấy số lượng dự báo bằng trung bình số lượng bán của 4 tuần gần nhất, làm tròn lên.
- **Given** sản phẩm có dưới 4 tuần dữ liệu, **When** tôi gửi yêu cầu, **Then** bị từ chối (422) với thông báo "chưa đủ dữ liệu" và không trả số dự báo.
- **Given** dịch vụ AI lỗi tạm thời, **When** job đang xử lý, **Then** áp dụng retry và DLQ như US-02, US-04.

## US-14: Đề xuất nhập hàng
Là một **nhân viên kho**, tôi muốn hệ thống gợi ý số lượng nên nhập, để tôi tạo đơn nhập nhanh và không bị thiếu hàng.

**AC:**
- **Given** có kết quả dự báo, **When** tôi tạo đề xuất, **Then** số nên nhập = dự báo + ngưỡng tồn tối thiểu − tồn hiện tại.
- **Given** kết quả tính ra số âm hoặc bằng 0 (tồn đã đủ), **When** tôi tạo đề xuất, **Then** số nên nhập là 0 và hệ thống không tạo đơn.
- **Given** đề xuất hợp lệ, **When** tôi gửi, **Then** đơn nhập được tạo với giá trị đơn = số lượng × đơn giá.

## US-15: Duyệt đơn nhập
Là một **Quản lý**, tôi muốn duyệt hoặc từ chối đơn nhập giá trị lớn, để kiểm soát chi tiêu.

**AC:**
- **Given** giá trị đơn từ 10.000.000 đồng trở lên, **When** đơn được tạo, **Then** trạng thái là `CHO_DUYET`.
- **Given** giá trị đơn dưới 10.000.000 đồng, **When** đơn được tạo, **Then** tự động `DA_DUYET`.
- **Given** đơn `CHO_DUYET`, **When** Quản lý duyệt, **Then** chuyển `DA_DUYET`; từ chối thì chuyển `TU_CHOI`.
- **Given** đơn không ở trạng thái `CHO_DUYET` (đã duyệt, đã từ chối, đã nhập), **When** duyệt hoặc từ chối lần nữa, **Then** bị từ chối (409) và trạng thái giữ nguyên.
- **Given** tôi là Nhân viên kho, **When** tôi duyệt hoặc từ chối, **Then** bị từ chối (403).
- **Given** đơn `DA_DUYET`, **When** nhân viên xác nhận nhập hàng, **Then** đơn chuyển `DA_NHAP` và tồn tăng đúng số lượng. Đơn chưa duyệt thì không nhập được (409).

## US-16: Cảnh báo sắp hết hàng
Là một **nhân viên kho**, tôi muốn thấy danh sách sản phẩm sắp hết, để nhập hàng kịp thời.

**AC:**
- **Given** tồn nhỏ hơn hoặc bằng ngưỡng tối thiểu, **When** tôi xem cảnh báo, **Then** sản phẩm có trong danh sách.
- **Given** tồn lớn hơn ngưỡng tối thiểu (dù chỉ hơn 1), **When** tôi xem cảnh báo, **Then** sản phẩm không có trong danh sách.

## US-17: Nhật ký thao tác (audit log)
Là một **Quản lý**, tôi muốn xem ai đã làm gì và lúc nào, để truy vết khi có sai sót.

**AC:**
- **Given** một thao tác thay đổi dữ liệu (thêm, sửa, xóa sản phẩm; nhập, xuất; duyệt đơn), **When** thao tác thành công, **Then** log ghi người làm, hành động, đối tượng và thời gian.
- **Given** tôi là Quản lý, **When** tôi xem log, **Then** thấy danh sách theo thời gian mới nhất trước.
- **Given** tôi là Nhân viên kho, **When** tôi xem log, **Then** bị từ chối (403).
- **Given** bất kỳ vai nào, **When** tôi cố sửa hoặc xóa log, **Then** hệ thống không cung cấp thao tác đó.

---

## 3. Truy vết nhanh (đầu vào cho RTM)
| Story | FR | Ưu tiên |
|---|---|---|
| US-07 | FR-09, FR-19 | Cao |
| US-08 | FR-10 | Trung bình |
| US-09 | FR-11, FR-19 | Cao |
| US-10, US-11 | FR-12 | Cao |
| US-12 | FR-13 | Cao |
| US-13 | FR-14 | Cao |
| US-14 | FR-15 | Cao |
| US-15 | FR-16 | Cao |
| US-16 | FR-17 | Trung bình |
| US-17 | FR-18 | Trung bình |
