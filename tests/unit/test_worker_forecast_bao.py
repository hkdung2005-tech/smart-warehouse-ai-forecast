"""Unit tests for worker forecast execution, retry, and DLQ (SCRUM-50 - Bao)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from worker import __main__ as worker_main
from worker.forecast_runner import ForecastInputError, parse_forecast_sku, run_forecast_job
from worker.gemini_client import GeminiError


def test_parse_forecast_sku():
    assert parse_forecast_sku("plain text payload") is None
    assert parse_forecast_sku('{"sku": "SKU-001"}') == "SKU-001"
    assert parse_forecast_sku('{"type": "forecast", "sku": " SKU-002 "}') == "SKU-002"
    assert parse_forecast_sku('{"type": "other", "sku": "SKU-003"}') is None
    assert parse_forecast_sku('{"sku": ""}') is None


def test_run_forecast_job_computes_numbers_and_calls_gemini(monkeypatch):
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    monkeypatch.setattr(
        "worker.forecast_runner.database.get_product_stock_info",
        lambda sku: {"sku": sku, "name": "Gao ST25", "stock": 10, "min_stock": 5},
    )
    monkeypatch.setattr(
        "worker.forecast_runner.database.get_weekly_sales",
        lambda sku: [10, 12, 14, 15],
    )
    monkeypatch.setattr(
        "worker.forecast_runner.generate",
        lambda prompt: "Du bao tuan toi tang nhe.",
    )

    result_json = run_forecast_job("SKU-001")
    result = json.loads(result_json)
    # avg(10,12,14,15) = 12.75 -> ceil = 13; suggested = max(0, 13 + 5 - 10) = 8
    assert result == {
        "sku": "SKU-001",
        "forecast_qty": 13,
        "suggested_qty": 8,
        "explanation": "Du bao tuan toi tang nhe.",
    }


def test_run_forecast_job_insufficient_data_raises_input_error(monkeypatch):
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "4")
    monkeypatch.setattr(
        "worker.forecast_runner.database.get_product_stock_info",
        lambda sku: {"sku": sku, "name": "Gao ST25", "stock": 10, "min_stock": 5},
    )
    monkeypatch.setattr(
        "worker.forecast_runner.database.get_weekly_sales",
        lambda sku: [10, 12, 14],
    )

    with pytest.raises(ForecastInputError):
        run_forecast_job("SKU-001")


class _FakeChannel:
    def __init__(self):
        self.published: list[tuple[str, bytes, dict]] = []
        self.acked: list[int] = []
        self.nacked: list[tuple[int, bool]] = []

    def basic_publish(self, exchange, routing_key, body, properties, mandatory=False):
        self.published.append((routing_key, body, properties.headers or {}))

    def basic_ack(self, delivery_tag):
        self.acked.append(delivery_tag)

    def basic_nack(self, delivery_tag, requeue=True):
        self.nacked.append((delivery_tag, requeue))


def test_worker_handle_forecast_retry_on_503_and_dlq_on_max_retries(monkeypatch):
    updates: list[tuple[str, str, str]] = []

    monkeypatch.setattr(worker_main.database, "get_status", lambda job_id: "pending")
    monkeypatch.setattr(
        worker_main.database,
        "update_job",
        lambda job_id, status, **kw: updates.append((job_id, status, kw["event"])),
    )
    monkeypatch.setattr(worker_main, "_rate_limit", lambda: None)

    def _raise_503(*args, **kwargs):
        raise GeminiError("Service unavailable", status_code=503)

    monkeypatch.setattr(worker_main, "run_forecast_job", _raise_503)

    # First failure (retry_count=0 < MAX_RETRIES=3) -> schedules retry.1s
    ch1 = _FakeChannel()
    body1 = json.dumps(
        {"job_id": "job-1", "payload": json.dumps({"sku": "SKU-001"}), "retry_count": 0}
    ).encode()
    worker_main._handle(ch1, SimpleNamespace(delivery_tag=1), None, body1)
    assert ch1.acked == [1]
    assert ch1.published[0][0] == f"{worker_main.MAIN_QUEUE}.retry.1s"
    assert ("job-1", "retrying", "retry_scheduled") in updates

    # Exhausted retries (retry_count=MAX_RETRIES) -> moves to DLQ
    updates.clear()
    ch2 = _FakeChannel()
    body2 = json.dumps(
        {
            "job_id": "job-2",
            "payload": json.dumps({"sku": "SKU-001"}),
            "retry_count": worker_main.MAX_RETRIES,
        }
    ).encode()
    worker_main._handle(ch2, SimpleNamespace(delivery_tag=2), None, body2)
    assert ch2.acked == [2]
    assert ch2.published[0][0] == worker_main.DLQ
    assert ("job-2", "failed", "moved_to_dlq") in updates


def test_worker_handle_forecast_input_error_fails_without_retry(monkeypatch):
    updates: list[tuple[str, str, str]] = []
    monkeypatch.setattr(worker_main.database, "get_status", lambda job_id: "pending")
    monkeypatch.setattr(
        worker_main.database,
        "update_job",
        lambda job_id, status, **kw: updates.append((job_id, status, kw["event"])),
    )

    def _raise_input_err(*args, **kwargs):
        raise ForecastInputError("Need at least 4 weeks")

    monkeypatch.setattr(worker_main, "run_forecast_job", _raise_input_err)

    ch = _FakeChannel()
    body = json.dumps(
        {"job_id": "job-3", "payload": json.dumps({"sku": "SKU-001"}), "retry_count": 0}
    ).encode()
    worker_main._handle(ch, SimpleNamespace(delivery_tag=3), None, body)
    assert ch.acked == [3]
    assert ch.published == []
    assert ("job-3", "failed", "failed") in updates
