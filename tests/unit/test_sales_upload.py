"""Unit tests for POST /sales/upload (SCRUM-48) - Dai."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies import create_access_token
from api.routers.sales import router as sales_router


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(self, skus: list[str] | None = None):
        self.skus = [{"sku": sku} for sku in (skus or ["SKU-001", "SKU-002"])]
        self.executed: list[tuple[str, tuple]] = []

    def transaction(self):
        return _FakeTransaction()

    async def fetch(self, query: str, *args):
        return self.skus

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
    app.include_router(sales_router)
    return TestClient(app)


def _auth_header(role: str = "QUAN_LY", username: str = "manager1") -> dict[str, str]:
    token = create_access_token(username, role)
    return {"Authorization": f"Bearer {token}"}


def test_upload_sales_csv_201_success(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn(skus=["SKU-001", "SKU-002"])
    client = _build_client(conn)

    csv_bytes = b"sku,date,quantity\nSKU-001,2026-12-01,10\nSKU-002,2026-12-02,0\n"
    res = client.post(
        "/sales/upload",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
        headers=_auth_header("QUAN_LY", "manager1"),
    )

    assert res.status_code == 201
    assert res.json() == {"rows_imported": 2}
    assert len(conn.executed) == 2
    assert conn.executed[0][1] == ("SKU-001", date(2026, 12, 1), 10)
    assert conn.executed[1][1] == ("SKU-002", date(2026, 12, 2), 0)


def test_upload_sales_csv_403_for_staff(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    res = client.post(
        "/sales/upload",
        files={"file": ("sales.csv", b"sku,date,quantity\n", "text/csv")},
        headers=_auth_header("NHAN_VIEN", "staff1"),
    )

    assert res.status_code == 403
    assert conn.executed == []


def test_upload_sales_csv_422_non_csv_extension(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    res = client.post(
        "/sales/upload",
        files={"file": ("sales.xlsx", b"dummy", "application/octet-stream")},
        headers=_auth_header(),
    )

    assert res.status_code == 422
    assert conn.executed == []


def test_upload_sales_csv_422_empty_file(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    res = client.post(
        "/sales/upload",
        files={"file": ("empty.csv", b"   \n", "text/csv")},
        headers=_auth_header(),
    )

    assert res.status_code == 422
    assert res.json() == {"detail": "Empty CSV file"}
    assert conn.executed == []


def test_upload_sales_csv_422_missing_column(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn()
    client = _build_client(conn)

    res = client.post(
        "/sales/upload",
        files={"file": ("sales.csv", b"sku,date\nSKU-001,2026-12-01\n", "text/csv")},
        headers=_auth_header(),
    )

    assert res.status_code == 422
    assert "quantity" in res.json()["detail"]
    assert conn.executed == []


def test_upload_sales_csv_422_invalid_rows_saves_nothing(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn(skus=["SKU-001"])
    client = _build_client(conn)

    csv_bytes = (
        b"sku,date,quantity\n"
        b"SKU-001,2026-12-01,10\n"
        b"SKU-999,2026-12-02,5\n"
        b"SKU-001,2026/12/03,-1\n"
    )
    res = client.post(
        "/sales/upload",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
        headers=_auth_header(),
    )

    assert res.status_code == 422
    assert res.json() == {"detail": "Invalid rows", "rows": [3, 4]}
    assert conn.executed == []


def test_upload_sales_csv_201_with_excel_utf8_bom(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-32-bytes-long!")
    conn = _FakeConn(skus=["SKU-001"])
    client = _build_client(conn)

    csv_bytes = b"\xef\xbb\xbfsku,date,quantity\nSKU-001,2026-12-01,15\n"
    res = client.post(
        "/sales/upload",
        files={"file": ("excel_export.csv", csv_bytes, "text/csv")},
        headers=_auth_header(),
    )

    assert res.status_code == 201
    assert res.json() == {"rows_imported": 1}
    assert len(conn.executed) == 1
    assert conn.executed[0][1] == ("SKU-001", date(2026, 12, 1), 15)
