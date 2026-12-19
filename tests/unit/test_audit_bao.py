"""Unit tests for audit logs endpoint (SCRUM-54 - Bao)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.audit import router as audit_router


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
    app.include_router(audit_router)
    return TestClient(app)


def test_audit_logs_permissions_and_read_only(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    rows = [
        {
            "id": 2,
            "username": "manager1",
            "action": "PRODUCT_DELETE",
            "target": "SKU-002",
            "created_at": datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc),
        },
        {
            "id": 1,
            "username": "staff1",
            "action": "STOCK_IN",
            "target": "SKU-001",
            "created_at": datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc),
        },
    ]
    client = _build_client(rows)

    # Unauthenticated -> 401
    assert client.get("/audit-logs").status_code == 401

    # Staff -> 403
    staff_token = create_access_token("staff1", "NHAN_VIEN")
    assert (
        client.get("/audit-logs", headers={"Authorization": f"Bearer {staff_token}"}).status_code
        == 403
    )

    # Manager -> 200 newest first
    mgr_token = create_access_token("manager1", "QUAN_LY")
    res = client.get("/audit-logs", headers={"Authorization": f"Bearer {mgr_token}"})
    assert res.status_code == 200
    assert res.json() == [
        {
            "id": 2,
            "user": "manager1",
            "action": "PRODUCT_DELETE",
            "target": "SKU-002",
            "created_at": "2026-12-19T15:00:00Z",
        },
        {
            "id": 1,
            "user": "staff1",
            "action": "STOCK_IN",
            "target": "SKU-001",
            "created_at": "2026-12-19T14:00:00Z",
        },
    ]

    # Read-only: PUT and DELETE return 405
    assert (
        client.put("/audit-logs", headers={"Authorization": f"Bearer {mgr_token}"}).status_code
        == 405
    )
    assert (
        client.delete("/audit-logs", headers={"Authorization": f"Bearer {mgr_token}"}).status_code
        == 405
    )
