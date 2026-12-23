"""Unit test cho worker: xử lý message, retry, DLQ, truy vấn DB, khai báo queue."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import worker.__main__ as consumer
from worker import config, database, gemini_client, queues
from worker.forecast_runner import ForecastInputError, parse_forecast_sku
from worker.gemini_client import GeminiError

METHOD = SimpleNamespace(delivery_tag=1)


def body(**extra):
    return json.dumps({"job_id": "j1", "payload": "hello", **extra}).encode()


@pytest.fixture
def db(monkeypatch):
    fake = MagicMock()
    fake.get_status.return_value = "pending"
    monkeypatch.setattr(consumer, "database", fake)
    monkeypatch.setattr(consumer, "_rate_limit", lambda: None)
    monkeypatch.setattr(consumer, "generate", lambda payload: "ok")
    monkeypatch.setattr(consumer.time, "sleep", lambda s: None)
    return fake


def run(message):
    channel = MagicMock()
    consumer._handle(channel, METHOD, None, message)
    return channel


def fail_with(monkeypatch, error):
    def boom(payload):
        raise error
    monkeypatch.setattr(consumer, "generate", boom)


@pytest.mark.parametrize("message", [
    b"not json", b"[1]", b'{"job_id": "", "payload": "x"}', body(retry_count=-1), body(retry_count=True),
])
def test_malformed_message_goes_to_dlq(db, message):
    channel = run(message)
    assert channel.basic_publish.call_args.kwargs["routing_key"] == consumer.DLQ
    channel.basic_ack.assert_called_once()


def test_malformed_message_requeued_if_dlq_publish_fails(db):
    channel = MagicMock()
    channel.basic_publish.side_effect = OSError
    consumer._handle(channel, METHOD, None, b"bad")
    channel.basic_nack.assert_called_once_with(1, requeue=True)


def test_success(db):
    run(body()).basic_ack.assert_called_once()
    assert db.update_job.call_args.args == ("j1", "completed")


def test_forecast_payload(db, monkeypatch):
    monkeypatch.setattr(consumer, "run_forecast_job", lambda sku, rate_limiter: "{}")
    run(json.dumps({"job_id": "j1", "payload": '{"type":"forecast","sku":"A"}'}).encode())
    assert db.update_job.call_args.kwargs["result"] == "{}"


def test_job_missing_in_db_requeued(db):
    db.get_status.return_value = None
    run(body()).basic_nack.assert_called_once_with(1, requeue=True)


@pytest.mark.parametrize("status,redrive", [("completed", False), ("failed", False)])
def test_finished_job_only_acked(db, status, redrive):
    db.get_status.return_value = status
    db.can_redrive_from_dlq.return_value = redrive
    run(body()).basic_ack.assert_called_once()
    db.update_job.assert_not_called()


def test_redrive_from_dlq_resets_retry(db):
    db.get_status.return_value = "failed"
    db.can_redrive_from_dlq.return_value = True
    run(body(retry_count=3))
    assert db.update_job.call_args.kwargs["retry_count"] == 0


@pytest.mark.parametrize("persist_error", [None, OSError])
def test_forecast_input_error(db, monkeypatch, persist_error):
    fail_with(monkeypatch, ForecastInputError("thiếu dữ liệu"))
    db.update_job.side_effect = [None, persist_error() if persist_error else None]
    channel = run(body())
    assert channel.basic_nack.called == bool(persist_error)


@pytest.mark.parametrize("retries,queue", [(0, "1s"), (1, "2s"), (2, "4s")])
def test_retry_backoff(db, monkeypatch, retries, queue):
    fail_with(monkeypatch, GeminiError("429", 429))
    channel = run(body(retry_count=retries))
    assert channel.basic_publish.call_args.kwargs["routing_key"].endswith(queue)


def test_retry_exhausted_goes_to_dlq(db, monkeypatch):
    fail_with(monkeypatch, GeminiError("500", 500))
    channel = run(body(retry_count=3))
    assert channel.basic_publish.call_args.kwargs["routing_key"] == consumer.DLQ
    assert db.update_job.call_args.kwargs["event"] == "moved_to_dlq"


def test_permanent_error_not_sent_to_dlq(db, monkeypatch):
    fail_with(monkeypatch, GeminiError("key sai", 401))
    channel = run(body())
    channel.basic_publish.assert_not_called()
    assert db.update_job.call_args.kwargs["event"] == "failed"


@pytest.mark.parametrize("retries", [0, 3])
def test_publish_failure_requeues(db, monkeypatch, retries):
    fail_with(monkeypatch, GeminiError("429", 429))
    channel = MagicMock()
    channel.basic_publish.side_effect = OSError
    consumer._handle(channel, METHOD, None, body(retry_count=retries))
    channel.basic_nack.assert_called_once_with(1, requeue=True)


def test_unexpected_error_requeues(db):
    db.get_status.side_effect = OSError
    run(body()).basic_nack.assert_called_once_with(1, requeue=True)


def test_rate_limit_waits(monkeypatch):
    waits = []
    monkeypatch.setattr(consumer.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(consumer.time, "sleep", waits.append)
    monkeypatch.setattr(consumer, "_last_call", 100.0)
    consumer._rate_limit()
    assert waits and waits[0] == pytest.approx(1 / consumer.RATE_LIMIT_PER_SECOND)


@pytest.mark.parametrize("fails", [False, True])
def test_main_loop_stops_cleanly(monkeypatch, fails):
    consumer._stop.clear()
    connection = MagicMock()

    def consume():
        if fails:
            monkeypatch.setattr(consumer.time, "sleep", lambda s: consumer._shutdown())
            raise OSError("lost")
        consumer._shutdown()

    connection.channel.return_value.start_consuming.side_effect = consume
    monkeypatch.setattr(consumer.pika, "BlockingConnection", lambda params: connection)
    consumer.main()
    connection.close.assert_called()
    consumer._stop.clear()


def fake_db(monkeypatch, one=None, many=(), rowcount=1):
    conn = MagicMock()
    cur = conn.__enter__.return_value.cursor.return_value.__enter__.return_value
    cur.fetchone.return_value = one
    cur.fetchall.return_value = list(many)
    cur.rowcount = rowcount
    monkeypatch.setattr(database.psycopg, "connect", lambda url: conn)
    return cur


def test_database_reads(monkeypatch):
    fake_db(monkeypatch, one=("pending",))
    assert database.get_status("j") == "pending"
    fake_db(monkeypatch, one=(True,))
    assert database.can_redrive_from_dlq("j") is True
    fake_db(monkeypatch)
    assert database.get_status("j") is None
    assert database.get_product_stock_info("A") is None
    fake_db(monkeypatch, one=("A", "Gạo", 1, 5), many=[(10,), (20,)])
    assert database.get_product_stock_info("A")["min_stock"] == 5
    assert database.get_weekly_sales("A") == [10, 20]


def test_update_job(monkeypatch):
    cur = fake_db(monkeypatch)
    database.update_job("j", "completed", result="r", retry_count=1, event="completed")
    assert "result = %s" in cur.execute.call_args_list[0].args[0]
    fake_db(monkeypatch, rowcount=0)
    with pytest.raises(LookupError):
        database.update_job("j", "failed", error="x", event="failed")


def test_declare_topology():
    channel = MagicMock()
    queues.declare_topology(channel)
    assert channel.queue_declare.call_count == 5


@pytest.mark.parametrize("value", ["abc", "0"])
def test_config_rejects_bad_integer(monkeypatch, value):
    monkeypatch.setenv("X_TEST", value)
    with pytest.raises(ValueError):
        config._integer("X_TEST", 1)


@pytest.mark.parametrize("payload", ["{sai", '{"type": "other", "sku": "A"}', '{"sku": " "}', "abc"])
def test_parse_forecast_sku_ignores_other_payloads(payload):
    assert parse_forecast_sku(payload) is None


@pytest.mark.parametrize("url,end", [
    ("https://x/{model}", "x/m"),
    ("https://x:generateContent", ":generateContent"),
    ("https://x/models", "models/m:generateContent"),
    ("https://x/v1beta", "v1beta/models/m:generateContent"),
    ("https://x", "v1beta/models/m:generateContent"),
])
def test_gemini_url(url, end):
    assert gemini_client._build_real_gemini_url(url, "m").endswith(end)


@pytest.mark.parametrize("data", [[], {}, {"candidates": [{}]}, {"candidates": [{"content": {"parts": [{"text": " "}]}}]}])
def test_gemini_bad_response(data):
    with pytest.raises(GeminiError):
        gemini_client._extract_gemini_text(data, 200)
