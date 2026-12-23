"""Unit test cho api/main.py: khởi động, /health, POST /jobs, GET /jobs/{id}."""
import uuid

import pytest
from fastapi.testclient import TestClient

from api import main
from tests.unit.fakes import NOW, Conn, Pool, Rabbit

client = TestClient(main.app)


def use(conn, rabbit=None):
    main.app.state.db_pool = Pool(conn)
    main.app.state.rmq_connection = rabbit or Rabbit()
    return main.app.state.rmq_connection


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("payload", ["", "   "])
def test_create_job_blank_payload_422(payload):
    use(Conn())
    assert client.post("/jobs", json={"payload": payload}).status_code == 422


def test_create_job_202_and_published():
    rabbit = use(Conn(NOW))
    response = client.post("/jobs", json={"payload": "abc"})
    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    assert response.json()["created_at"] == "2026-12-23T10:00:00Z"
    assert rabbit.published == [main.MAIN_QUEUE]


def test_create_job_database_down_503():
    use(Conn(OSError("db down")))
    assert client.post("/jobs", json={"payload": "abc"}).status_code == 503


@pytest.mark.parametrize("error", [OSError("down"), RuntimeError("closed")])
@pytest.mark.parametrize("after", [(), (OSError("db down"),)])
def test_create_job_publish_failure_503(error, after):
    use(Conn(NOW, None, *after), Rabbit(error))
    assert client.post("/jobs", json={"payload": "abc"}).status_code == 503


def test_create_job_published_log_failure_still_202():
    use(Conn(NOW, None, OSError("log failed")))
    assert client.post("/jobs", json={"payload": "abc"}).status_code == 202


def test_get_job_200_404_503():
    job_id = uuid.uuid4()
    row = dict(job_id=str(job_id), status="completed", result="ok", error_message=None,
               retry_count=0, created_at=NOW.replace(tzinfo=None), updated_at=NOW)
    use(Conn(row))
    assert client.get(f"/jobs/{job_id}").json()["status"] == "completed"
    use(Conn(None))
    assert client.get(f"/jobs/{job_id}").status_code == 404
    use(Conn(OSError("db down")))
    assert client.get(f"/jobs/{job_id}").status_code == 503


def _patch_startup(monkeypatch, failures):
    pool, rabbit, calls = Pool(Conn()), Rabbit(), []

    async def create_pool(*args, **kwargs):
        return pool

    async def connect(url):
        calls.append(url)
        if len(calls) <= failures:
            raise OSError("not ready")
        return rabbit

    async def no_sleep(_):
        return None

    monkeypatch.setattr(main.asyncpg, "create_pool", create_pool)
    monkeypatch.setattr(main.aio_pika, "connect_robust", connect)
    monkeypatch.setattr(main.asyncio, "sleep", no_sleep)
    return pool, rabbit


def test_startup_retries_rabbitmq_then_closes(monkeypatch):
    pool, rabbit = _patch_startup(monkeypatch, failures=2)
    with TestClient(main.app):
        assert rabbit.queues == [main.DLQ, main.MAIN_QUEUE]
    assert pool.closed


def test_startup_gives_up_after_5_attempts(monkeypatch):
    _patch_startup(monkeypatch, failures=5)
    with pytest.raises(OSError):
        with TestClient(main.app):
            pass
