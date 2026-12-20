"""Unit tests for POST /forecasts and GET /forecasts/{job_id} (SCRUM-58) - Dai."""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.forecasts import router as forecasts_router


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(
        self,
        *,
        existing_skus: set[str] | None = None,
        weekly_counts: dict[str, int] | None = None,
        jobs_by_id: dict[uuid.UUID, dict] | None = None,
    ):
        self.existing_skus = existing_skus if existing_skus is not None else {"SKU-001"}
        self.weekly_counts = weekly_counts if weekly_counts is not None else {"SKU-001": 4}
        self.jobs_by_id = jobs_by_id if jobs_by_id is not None else {}
        self.executed: list[tuple[str, tuple]] = []

    def transaction(self):
        return _FakeTransaction()

    async def fetchrow(self, query: str, *args):
        q = query.strip()
        if "FROM products" in q:
            sku = args[0]
            return {"sku": sku} if sku in self.existing_skus else None
        if "FROM jobs" in q:
            job_id = args[0]
            return self.jobs_by_id.get(job_id)
        return None

    async def fetch(self, query: str, *args):
        q = query.strip()
        if "FROM weeks" in q:
            sku = args[0]
            count = self.weekly_counts.get(sku, 0)
            return [{"weekly_qty": 10} for _ in range(count)]
        return []

    async def execute(self, query: str, *args):
        self.executed.append((query.strip(), args))


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


class _FakeExchange:
    def __init__(self, rmq: _FakeRmqConnection):
        self.rmq = rmq

    async def publish(self, message, routing_key: str, mandatory: bool = False):
        if self.rmq.publish_error is not None:
            raise self.rmq.publish_error
        self.rmq.published.append(
            {
                "routing_key": routing_key,
                "mandatory": mandatory,
                "body": json.loads(message.body.decode("utf-8")),
                "content_type": message.content_type,
                "delivery_mode": message.delivery_mode,
            }
        )


class _FakeChannel:
    def __init__(self, rmq: _FakeRmqConnection):
        self.default_exchange = _FakeExchange(rmq)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeRmqConnection:
    def __init__(self, publish_error: Exception | None = None):
        self.publish_error = publish_error
        self.published: list[dict] = []

    def channel(self, publisher_confirms: bool = True):
        return _FakeChannel(self)


def _build_client(conn: _FakeConn, rmq: _FakeRmqConnection | None = None) -> TestClient:
    app = FastAPI()
    app.state.db_pool = _FakePool(conn)
    app.state.rmq_connection = rmq if rmq is not None else _FakeRmqConnection()
    app.include_router(forecasts_router)
    return TestClient(app)


def _auth_header(role: str = "QUAN_LY", username: str = "manager1") -> dict[str, str]:
    token = create_access_token(username, role)
    return {"Authorization": f"Bearer {token}"}


def test_create_forecast_202_success_and_payload_json(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    conn = _FakeConn(existing_skus={"SKU-001"}, weekly_counts={"SKU-001": 5})
    rmq = _FakeRmqConnection()
    client = _build_client(conn, rmq)

    res = client.post(
        "/forecasts",
        json={"sku": "SKU-001"},
        headers=_auth_header("QUAN_LY", "manager1"),
    )

    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "pending"
    parsed_job_id = uuid.UUID(body["job_id"])

    insert_jobs = [e for e in conn.executed if e[0].startswith("INSERT INTO jobs")]
    assert len(insert_jobs) == 1
    assert insert_jobs[0][1][0] == parsed_job_id
    assert isinstance(insert_jobs[0][1][1], str)
    assert json.loads(insert_jobs[0][1][1]) == {"type": "forecast", "sku": "SKU-001"}

    insert_logs = [e for e in conn.executed if e[0].startswith("INSERT INTO job_logs")]
    assert len(insert_logs) == 2
    assert "'created'" in insert_logs[0][0]
    assert "'published'" in insert_logs[1][0]

    assert len(rmq.published) == 1
    msg = rmq.published[0]
    assert msg["routing_key"] == "jobs"
    assert msg["mandatory"] is True
    assert msg["body"]["job_id"] == str(parsed_job_id)
    assert msg["body"]["retry_count"] == 0
    assert json.loads(msg["body"]["payload"]) == {"type": "forecast", "sku": "SKU-001"}


def test_create_forecast_202_exact_4_weeks(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    conn = _FakeConn(existing_skus={"SKU-001"}, weekly_counts={"SKU-001": 4})
    rmq = _FakeRmqConnection()
    client = _build_client(conn, rmq)

    res = client.post("/forecasts", json={"sku": "SKU-001"}, headers=_auth_header())

    assert res.status_code == 202
    assert res.json()["status"] == "pending"
    assert len(rmq.published) == 1


def test_create_forecast_404_unknown_sku(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn(existing_skus={"SKU-001"})
    rmq = _FakeRmqConnection()
    client = _build_client(conn, rmq)

    res = client.post("/forecasts", json={"sku": "SKU-999"}, headers=_auth_header())

    assert res.status_code == 404
    assert conn.executed == []
    assert rmq.published == []


def test_create_forecast_422_insufficient_3_weeks_creates_no_job(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    conn = _FakeConn(existing_skus={"SKU-001"}, weekly_counts={"SKU-001": 3})
    rmq = _FakeRmqConnection()
    client = _build_client(conn, rmq)

    res = client.post("/forecasts", json={"sku": "SKU-001"}, headers=_auth_header())

    assert res.status_code == 422
    assert res.json() == {"detail": "Insufficient data"}
    assert conn.executed == []
    assert rmq.published == []


def test_forecasts_403_for_staff(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    post_res = client.post(
        "/forecasts",
        json={"sku": "SKU-001"},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    get_res = client.get(
        f"/forecasts/{uuid.uuid4()}",
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )

    assert post_res.status_code == 403
    assert get_res.status_code == 403
    assert conn.executed == []


def test_forecasts_401_without_token(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    post_res = client.post("/forecasts", json={"sku": "SKU-001"})
    get_res = client.get(f"/forecasts/{uuid.uuid4()}")

    assert post_res.status_code == 401
    assert get_res.status_code == 401
    assert conn.executed == []


def test_create_forecast_503_publish_failure_marks_job_failed(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    conn = _FakeConn(existing_skus={"SKU-001"}, weekly_counts={"SKU-001": 4})
    rmq = _FakeRmqConnection(publish_error=RuntimeError("RabbitMQ down"))
    client = _build_client(conn, rmq)

    res = client.post("/forecasts", json={"sku": "SKU-001"}, headers=_auth_header())

    assert res.status_code == 503
    update_jobs = [e for e in conn.executed if e[0].startswith("UPDATE jobs")]
    assert len(update_jobs) == 1
    assert "status = 'failed'" in update_jobs[0][0]
    assert "Publish to queue failed" in update_jobs[0][0]
    insert_logs = [e for e in conn.executed if e[0].startswith("INSERT INTO job_logs")]
    assert any("'publish_failed'" in e[0] for e in insert_logs)


def test_get_forecast_200_completed_parses_result_object(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    job_id = uuid.uuid4()
    result_obj = {
        "sku": "SKU-001",
        "forecast_qty": 15,
        "suggested_qty": 10,
        "explanation": "Nhu cau on dinh.",
    }
    conn = _FakeConn(
        jobs_by_id={
            job_id: {
                "job_id": job_id,
                "status": "completed",
                "result": json.dumps(result_obj, ensure_ascii=False),
                "error_message": None,
            }
        }
    )
    client = _build_client(conn)

    res = client.get(f"/forecasts/{job_id}", headers=_auth_header())

    assert res.status_code == 200
    assert res.json() == {
        "job_id": str(job_id),
        "status": "completed",
        "result": result_obj,
        "error_message": None,
    }


def test_get_forecast_200_pending_returns_null_result(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    job_id = uuid.uuid4()
    conn = _FakeConn(
        jobs_by_id={
            job_id: {
                "job_id": job_id,
                "status": "pending",
                "result": None,
                "error_message": None,
            }
        }
    )
    client = _build_client(conn)

    res = client.get(f"/forecasts/{job_id}", headers=_auth_header())

    assert res.status_code == 200
    assert res.json() == {
        "job_id": str(job_id),
        "status": "pending",
        "result": None,
        "error_message": None,
    }


def test_get_forecast_200_non_json_result_returns_raw_string(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    job_id = uuid.uuid4()
    conn = _FakeConn(
        jobs_by_id={
            job_id: {
                "job_id": job_id,
                "status": "completed",
                "result": "plain text result",
                "error_message": None,
            }
        }
    )
    client = _build_client(conn)

    res = client.get(f"/forecasts/{job_id}", headers=_auth_header())

    assert res.status_code == 200
    assert res.json()["result"] == "plain text result"


def test_get_forecast_404_not_found(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn(jobs_by_id={})
    client = _build_client(conn)

    res = client.get(f"/forecasts/{uuid.uuid4()}", headers=_auth_header())

    assert res.status_code == 404


def test_get_forecast_422_invalid_uuid(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    res = client.get("/forecasts/not-a-uuid", headers=_auth_header())

    assert res.status_code == 422
