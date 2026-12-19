"""Unit tests for purchase orders decision table and endpoints (SCRUM-52 - Bao)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.orders import (
    OrderPermissionError,
    OrderStateConflictError,
    compute_initial_order_status,
    router as orders_router,
    validate_order_transition,
)


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(self, *, fetchrow_results=None, fetch_result=None):
        self._fetchrow_queue = list(fetchrow_results or [])
        self.fetch_result = fetch_result if fetch_result is not None else []
        self.executed: list[tuple[str, tuple]] = []

    def transaction(self):
        return _FakeTransaction()

    async def fetchrow(self, query: str, *args):
        if self._fetchrow_queue:
            return self._fetchrow_queue.pop(0)
        return None

    async def fetch(self, query: str, *args):
        return self.fetch_result

    async def execute(self, query: str, *args):
        self.executed.append((query.strip(), args))


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _build_client(conn: _FakeConn) -> TestClient:
    app = FastAPI()
    app.state.db_pool = _FakePool(conn)
    app.include_router(orders_router)
    return TestClient(app)


def _auth_header(role: str = "QUAN_LY", username: str = "manager1") -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(username, role)}"}


def test_initial_order_status_threshold():
    assert compute_initial_order_status(9_975_000, threshold=10_000_000) == "DA_DUYET"
    assert compute_initial_order_status(10_000_000, threshold=10_000_000) == "CHO_DUYET"
    assert compute_initial_order_status(10_025_000, threshold=10_000_000) == "CHO_DUYET"


@pytest.mark.parametrize(
    ("role", "current_status", "action", "expected"),
    [
        ("QUAN_LY", "CHO_DUYET", "approve", "DA_DUYET"),
        ("QUAN_LY", "CHO_DUYET", "reject", "TU_CHOI"),
        ("QUAN_LY", "DA_DUYET", "receive", "DA_NHAP"),
        ("NHAN_VIEN", "DA_DUYET", "receive", "DA_NHAP"),
    ],
)
def test_order_transition_decision_table_valid(role, current_status, action, expected):
    assert validate_order_transition(current_status, action, role) == expected


@pytest.mark.parametrize(
    ("role", "current_status", "action", "exc_type"),
    [
        ("NHAN_VIEN", "CHO_DUYET", "approve", OrderPermissionError),
        ("NHAN_VIEN", "CHO_DUYET", "reject", OrderPermissionError),
        ("QUAN_LY", "DA_DUYET", "approve", OrderStateConflictError),
        ("QUAN_LY", "TU_CHOI", "approve", OrderStateConflictError),
        ("QUAN_LY", "DA_NHAP", "approve", OrderStateConflictError),
        ("QUAN_LY", "DA_DUYET", "reject", OrderStateConflictError),
        ("NHAN_VIEN", "CHO_DUYET", "receive", OrderStateConflictError),
        ("NHAN_VIEN", "TU_CHOI", "receive", OrderStateConflictError),
        ("NHAN_VIEN", "DA_NHAP", "receive", OrderStateConflictError),
    ],
)
def test_order_transition_decision_table_invalid(role, current_status, action, exc_type):
    with pytest.raises(exc_type):
        validate_order_transition(current_status, action, role)


def test_create_purchase_order_auto_approve_and_pending(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    monkeypatch.setenv("APPROVAL_THRESHOLD", "10000000")

    # 399 * 25000 = 9,975,000 -> DA_DUYET
    conn_low = _FakeConn(
        fetchrow_results=[
            {"sku": "SKU-001", "unit_price": 25000},
            {
                "id": 1,
                "sku": "SKU-001",
                "quantity": 399,
                "unit_price": 25000,
                "total_value": 9_975_000,
                "status": "DA_DUYET",
            },
        ]
    )
    res_low = _build_client(conn_low).post(
        "/purchase-orders",
        json={"sku": "SKU-001", "quantity": 399},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_low.status_code == 201
    assert res_low.json()["status"] == "DA_DUYET"
    assert res_low.json()["total_value"] == 9_975_000

    # 400 * 25000 = 10,000,000 -> CHO_DUYET
    conn_high = _FakeConn(
        fetchrow_results=[
            {"sku": "SKU-001", "unit_price": 25000},
            {
                "id": 2,
                "sku": "SKU-001",
                "quantity": 400,
                "unit_price": 25000,
                "total_value": 10_000_000,
                "status": "CHO_DUYET",
            },
        ]
    )
    res_high = _build_client(conn_high).post(
        "/purchase-orders",
        json={"sku": "SKU-001", "quantity": 400},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_high.status_code == 201
    assert res_high.json()["status"] == "CHO_DUYET"


def test_approve_reject_and_receive_endpoints(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")

    # Staff cannot approve -> 403
    res_403 = _build_client(_FakeConn()).post(
        "/purchase-orders/1/approve",
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_403.status_code == 403

    # Manager approves CHO_DUYET -> 200 DA_DUYET
    conn_app = _FakeConn(
        fetchrow_results=[
            {"id": 1, "sku": "SKU-001", "quantity": 400, "unit_price": 25000, "total_value": 10_000_000, "status": "CHO_DUYET"},
            {"id": 1, "sku": "SKU-001", "quantity": 400, "unit_price": 25000, "total_value": 10_000_000, "status": "DA_DUYET", "approved_by": "manager1"},
        ]
    )
    res_app = _build_client(conn_app).post("/purchase-orders/1/approve", headers=_auth_header("QUAN_LY"))
    assert res_app.status_code == 200
    assert res_app.json()["status"] == "DA_DUYET"

    # Receive DA_DUYET increases stock atomically
    conn_rcv = _FakeConn(
        fetchrow_results=[
            {"id": 1, "sku": "SKU-001", "quantity": 50, "status": "DA_DUYET"},
            {"sku": "SKU-001", "stock": 10},
        ]
    )
    res_rcv = _build_client(conn_rcv).post(
        "/purchase-orders/1/receive",
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_rcv.status_code == 200
    assert res_rcv.json()["status"] == "DA_NHAP"
    assert res_rcv.json()["stock"] == 60
    assert any("INSERT INTO stock_movements" in sql for sql, _ in conn_rcv.executed)
    assert any("INSERT INTO audit_logs" in sql for sql, _ in conn_rcv.executed)


def test_list_purchase_orders_filter_and_invalid_status(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    row = {
        "id": 1,
        "sku": "SKU-001",
        "quantity": 10,
        "unit_price": 25000,
        "total_value": 250000,
        "status": "CHO_DUYET",
        "created_by": "staff1",
        "approved_by": None,
        "created_at": datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
    }
    client = _build_client(_FakeConn(fetch_result=[row]))
    res = client.get("/purchase-orders?status=CHO_DUYET", headers=_auth_header())
    assert res.status_code == 200
    assert len(res.json()) == 1

    res_bad = client.get("/purchase-orders?status=INVALID", headers=_auth_header())
    assert res_bad.status_code == 422
