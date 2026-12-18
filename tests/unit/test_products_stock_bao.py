"""Unit tests for Products CRUD (SCRUM-46) and Stock In/Out (SCRUM-47) - Bao."""

from __future__ import annotations

from contextlib import asynccontextmanager

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.products import router as products_router
from api.routers.stock import (
    InsufficientStockError,
    compute_stock_after_out,
    router as stock_router,
)


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(self, *, fetchrow_result=None, fetch_result=None, fetchval_result=None, error=None):
        self.fetchrow_result = fetchrow_result
        self.fetch_result = fetch_result if fetch_result is not None else []
        self.fetchval_result = fetchval_result
        self.error = error
        self.executed: list[tuple[str, tuple]] = []

    def transaction(self):
        return _FakeTransaction()

    async def fetchrow(self, query: str, *args):
        if self.error is not None:
            raise self.error
        return self.fetchrow_result

    async def fetch(self, query: str, *args):
        if self.error is not None:
            raise self.error
        return self.fetch_result

    async def fetchval(self, query: str, *args):
        if self.error is not None:
            raise self.error
        return self.fetchval_result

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
    app.include_router(products_router)
    app.include_router(stock_router)
    return TestClient(app)


def _auth_header(role: str = "QUAN_LY", username: str = "manager1") -> dict[str, str]:
    token = create_access_token(username, role)
    return {"Authorization": f"Bearer {token}"}


def test_compute_stock_after_out_boundary_cases():
    assert compute_stock_after_out(10, 9) == 1
    assert compute_stock_after_out(10, 10) == 0
    with pytest.raises(InsufficientStockError):
        compute_stock_after_out(10, 11)
    with pytest.raises(ValueError):
        compute_stock_after_out(10, 0)


def test_create_product_201_and_409_and_422(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    product_row = {
        "sku": "SKU-001",
        "name": "Gao ST25",
        "stock": 10,
        "min_stock": 5,
        "unit_price": 25000,
    }
    conn = _FakeConn(fetchrow_result=product_row)
    client = _build_client(conn)

    res = client.post("/products", json=product_row, headers=_auth_header("NHAN_VIEN", "staff1"))
    assert res.status_code == 201
    assert res.json() == product_row
    assert any("INSERT INTO audit_logs" in sql for sql, _ in conn.executed)

    res_422 = client.post(
        "/products",
        json={"sku": "SKU-002", "name": "Test", "stock": -1, "min_stock": 0, "unit_price": 1000},
        headers=_auth_header(),
    )
    assert res_422.status_code == 422

    conn_dup = _FakeConn(error=asyncpg.UniqueViolationError("duplicate key"))
    res_409 = _build_client(conn_dup).post("/products", json=product_row, headers=_auth_header())
    assert res_409.status_code == 409


def test_get_and_update_product(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    product_row = {
        "sku": "SKU-001",
        "name": "Gao ST25",
        "stock": 10,
        "min_stock": 5,
        "unit_price": 25000,
    }
    client = _build_client(_FakeConn(fetch_result=[product_row]))
    assert client.get("/products?q=gao", headers=_auth_header()).status_code == 200

    assert _build_client(_FakeConn(fetchrow_result=None)).get("/products/NOPE", headers=_auth_header()).status_code == 404

    updated = {**product_row, "name": "Gao ST25 Moi", "unit_price": 30000}
    conn_put = _FakeConn(fetchrow_result=updated)
    res_put = _build_client(conn_put).put(
        "/products/SKU-001",
        json={"name": "Gao ST25 Moi", "min_stock": 5, "unit_price": 30000},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_put.status_code == 200
    assert res_put.json()["name"] == "Gao ST25 Moi"


def test_delete_product_permissions_and_conflict(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")

    # Staff cannot delete -> 403
    res_403 = _build_client(_FakeConn()).delete(
        "/products/SKU-001",
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_403.status_code == 403

    # Manager deletes unused product -> 204
    conn_ok = _FakeConn(fetchval_result="SKU-001")
    res_204 = _build_client(conn_ok).delete("/products/SKU-001", headers=_auth_header("QUAN_LY"))
    assert res_204.status_code == 204
    assert any("PRODUCT_DELETE" in sql for sql, _ in conn_ok.executed)

    # Product with stock movements -> 409
    conn_fk = _FakeConn(error=asyncpg.ForeignKeyViolationError("fk violation"))
    res_409 = _build_client(conn_fk).delete("/products/SKU-001", headers=_auth_header("QUAN_LY"))
    assert res_409.status_code == 409


def test_stock_in_and_out_transaction_and_over_stock_409(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")

    conn_in = _FakeConn(fetchrow_result={"sku": "SKU-001", "stock": 10})
    res_in = _build_client(conn_in).post(
        "/stock/in",
        json={"sku": "SKU-001", "quantity": 5},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_in.status_code == 201
    assert res_in.json() == {"sku": "SKU-001", "stock": 15}
    assert any("INSERT INTO stock_movements" in sql for sql, _ in conn_in.executed)
    assert any("INSERT INTO audit_logs" in sql for sql, _ in conn_in.executed)

    conn_out_exact = _FakeConn(fetchrow_result={"sku": "SKU-001", "stock": 10})
    res_out_exact = _build_client(conn_out_exact).post(
        "/stock/out",
        json={"sku": "SKU-001", "quantity": 10},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_out_exact.status_code == 201
    assert res_out_exact.json() == {"sku": "SKU-001", "stock": 0}

    conn_out_over = _FakeConn(fetchrow_result={"sku": "SKU-001", "stock": 10})
    res_out_over = _build_client(conn_out_over).post(
        "/stock/out",
        json={"sku": "SKU-001", "quantity": 11},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )
    assert res_out_over.status_code == 409
    assert res_out_over.json() == {"detail": "Insufficient stock"}
    assert conn_out_over.executed == []
