# Load test k6 (SCRUM-66)

Kịch bản kiểm thử hiệu năng bằng **k6** (chạy qua Docker image `grafana/k6:latest`, không cần cài k6 global trên máy) cho `TC-PRF-01`, `TC-PRF-02`, `TC-PRF-03` (`docs/test-cases-phase2.md`).

## 1. Cấu hình kịch bản (`forecast_jobs.js`)
- Gửi liên tục `POST /jobs` với payload duy nhất (`id=<vu>-<iter>-<ts>-<rand> ...`), thời gian chờ ngẫu nhiên `0.1s–0.5s` (tương đương `loadtest/locustfile.py`).
- Hàm `setup()` tự động gọi `POST /admin/reset` trên Mock Gemini trước mỗi lần chạy.
- Export đủ `min`, `avg`, `med`, `p(90)`, `p(95)`, `p(99)`, `max` và custom metrics: `status_202_count`, `status_5xx_rate`.
- Thresholds: `http_req_duration: ['p(95)<1000']`, `status_5xx_rate: ['rate==0']`.

## 2. Cách chạy (1x và 10x)

Đảm bảo Docker Compose đang chạy (`docker compose up -d`). Reset DB trước mỗi mức tải:

```powershell
# 1. Reset DB trước khi chạy 1x
docker compose exec -T postgres psql -U warehouse -d warehouse_db -c "TRUNCATE TABLE job_logs, jobs;"

# 2. Chạy mức 1x (3 VUs, 60 giây)
docker run --rm --network smart-warehouse-ai-forecast_default `
  -v "${PWD}\loadtest\k6:/scripts:ro" `
  -v "${PWD}\docs\test-evidence\TC-PRF-01:/evidence" `
  -e BASE_URL=http://api:8000 -e MOCK_URL=http://gemini:9000 `
  -e VUS=3 -e DURATION=60s `
  grafana/k6:latest run --summary-export=/evidence/k6_1x_summary.json /scripts/forecast_jobs.js

# 3. Reset DB trước khi chạy 10x
docker compose exec -T postgres psql -U warehouse -d warehouse_db -c "TRUNCATE TABLE job_logs, jobs;"

# 4. Chạy mức 10x (30 VUs, 60 giây)
docker run --rm --network smart-warehouse-ai-forecast_default `
  -v "${PWD}\loadtest\k6:/scripts:ro" `
  -v "${PWD}\docs\test-evidence\TC-PRF-01:/evidence" `
  -e BASE_URL=http://api:8000 -e MOCK_URL=http://gemini:9000 `
  -e VUS=30 -e DURATION=60s `
  grafana/k6:latest run --summary-export=/evidence/k6_10x_summary.json /scripts/forecast_jobs.js

# 5. Chờ hàng đợi về 0 rồi đối chiếu DB
docker compose exec -T rabbitmq rabbitmqctl list_queues name messages messages_ready messages_unacknowledged
docker compose exec -T postgres psql -U warehouse -d warehouse_db -c "SELECT status, COUNT(*) FROM jobs GROUP BY status ORDER BY status;"
```

*(Trên bash/Linux thay `${PWD}` bằng `$(pwd)` và dấu nối dòng `` ` `` bằng `\`).*

## 3. Kết quả chạy thật (23/12/2026, commit `main` `388ca14`)

*(Lưu ý: `http_reqs` bao gồm 1 request `POST /admin/reset` trong `setup()`; số request `POST /jobs` thành công xem cột `status_202_count`).*

| Mức tải | TC ID | VUs / Thời gian | `status_202_count` | Lỗi 5xx | Throughput | Median | Avg | p95 | p99 | Max | DB `completed` | Queue còn lại | Kết quả |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **1x** | `TC-PRF-01` | 3 / 60s | **582** | 0 (0.00%) | 9.69 req/s | 10.78 ms | 11.50 ms | 13.02 ms | 15.86 ms | 168.24 ms | **582** | 0 | **Pass** |
| **10x** | `TC-PRF-02`, `03` | 30 / 60s | **5601** | 0 (0.00%) | 92.72 req/s | 9.79 ms | 18.77 ms | **69.81 ms** (< 1000 ms) | 207.61 ms | 296.56 ms | **5601** | 0 | **Pass** |

- Mock Gemini `/admin/stats`: `total_requests = 582` (1x) và `5601` (10x), khớp 100% với `status_202_count` và PostgreSQL (`0` job `pending` / `processing` / `retrying` / `failed`, `0` lỗi API log).
- Bằng chứng gốc lưu tại `docs/test-evidence/TC-PRF-01/`: `k6_1x_summary.json`, `k6_10x_summary.json`, `k6_retest_2026-12-23.log`.
