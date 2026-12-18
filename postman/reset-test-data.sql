-- Chạy trước mỗi lần chạy lại bộ Postman (SCRUM-64): mở khóa tài khoản và xóa dữ liệu thử.
UPDATE users SET failed_attempts = 0, locked_until = NULL;
TRUNCATE audit_logs, stock_movements, products CASCADE;
