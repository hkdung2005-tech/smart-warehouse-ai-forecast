"""Unit tests for low-stock alerts (SCRUM-53 - Bao)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.alerts import is_low_stock, router as alerts_router


class _FakeConn:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, query: str, *args):
        return self.rows


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _build_client(rows) -> TestClient:
    app = FastAPI()
    app.state.db_pool = _FakePool(_FakeConn(rows))
    app.include_router(alerts_router)
    return TestClient(app)


def test_is_low_stock_boundary():
    assert is_low_stock(4, 5) is True
    assert is_low_stock(5, 5) is True
    assert is_low_stock(6, 5) is False


def test_get_alerts_requires_auth_and_returns_low_stock(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    rows = [
        {"sku": "SKU-001", "name": "Gao ST25", "stock": 5, "min_stock": 5},
        {"sku": "SKU-002", "name": "Duong", "stock": 2, "min_stock": 10},
        {"sku": "SKU-003", "name": "Muoi", "stock": 11, "min_stock": 10},
    ]
    client = _build_client(rows)

    assert client.get("/alerts").status_code == 401

    staff_token = create_access_token("staff1", "NHAN_VIEN")
    res = client.get("/alerts", headers={"Authorization": f"Bearer {staff_token}"})
    assert res.status_code == 200
    assert res.json() == [
        {"sku": "SKU-001", "name": "Gao ST25", "stock": 5, "min_stock": 5},
        {"sku": "SKU-002", "name": "Duong", "stock": 2, "min_stock": 10},
    ]
