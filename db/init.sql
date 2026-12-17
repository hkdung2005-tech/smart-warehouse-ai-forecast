-- ============================================================
-- Smart Warehouse AI Forecast — Database Initialization
-- SCRUM-13 | Chạy tự động khi container postgres khởi động lần đầu
-- ============================================================

-- status dùng VARCHAR(20) + CHECK constraint thay vì custom ENUM
-- để Worker (psycopg) có thể UPDATE trực tiếp bằng string không cần cast
-- 5 giá trị theo API contract mục 2

-- ─────────────────────────────────────────────
-- Bảng jobs
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS jobs (
    job_id        UUID         PRIMARY KEY,
    payload       TEXT         NOT NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'pending'
                               CHECK (status IN ('pending','processing','retrying','completed','failed')),
    result        TEXT,
    error_message TEXT,
    retry_count   INTEGER      NOT NULL DEFAULT 0,
    created_at    TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- Bảng job_logs  (1 jobs → nhiều job_logs)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS job_logs (
    log_id     BIGSERIAL    PRIMARY KEY,
    job_id     UUID         NOT NULL REFERENCES jobs (job_id) ON DELETE CASCADE,
    event      VARCHAR(50)  NOT NULL,
    -- API ghi:    created | published | publish_failed
    -- Worker ghi: processing | completed | retry_scheduled | moved_to_dlq | failed
    created_at TIMESTAMP  NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- Bảng users (SCRUM-45: xác thực & phân quyền)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    user_id         BIGSERIAL    PRIMARY KEY,
    username        VARCHAR(50)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(20)  NOT NULL CHECK (role IN ('QUAN_LY', 'NHAN_VIEN')),
    failed_attempts INTEGER      NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- Bảng products (SCRUM-46: quản lý sản phẩm)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products (
    sku        VARCHAR(30)  PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    stock      INTEGER      NOT NULL DEFAULT 0 CHECK (stock >= 0),
    min_stock  INTEGER      NOT NULL DEFAULT 0 CHECK (min_stock >= 0),
    unit_price BIGINT       NOT NULL CHECK (unit_price > 0),
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- Bảng stock_movements (SCRUM-47: nhập/xuất kho)
-- ON DELETE RESTRICT để chặn xóa sản phẩm đã có phiếu (409)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS stock_movements (
    movement_id   BIGSERIAL   PRIMARY KEY,
    sku           VARCHAR(30) NOT NULL REFERENCES products (sku) ON DELETE RESTRICT,
    movement_type VARCHAR(10) NOT NULL CHECK (movement_type IN ('IN', 'OUT')),
    quantity      INTEGER     NOT NULL CHECK (quantity > 0),
    created_by    VARCHAR(50) NOT NULL REFERENCES users (username),
    note          TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
