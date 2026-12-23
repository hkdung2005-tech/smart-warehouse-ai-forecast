"""Unit test nhánh lỗi của các router: 503 khi mất DB, 404, 409, 422."""
import uuid

import asyncpg
import pytest
from fastapi.testclient import TestClient

from api import main
from api.dependencies import create_access_token
from tests.unit.fakes import NOW, Conn, Pool, Rabbit

client = TestClient(main.app)
AUTH = {"Authorization": "Bearer " + create_access_token("manager1", "QUAN_LY")}
PRODUCT = {"sku": "A", "name": "Gạo", "stock": 1, "min_stock": 1, "unit_price": 1000}
UPDATE = {"name": "Gạo", "min_stock": 1, "unit_price": 1000}
CSV = {"file": ("s.csv", b"sku,date,quantity\nA,2026-12-01,5\n", "text/csv")}


def use(conn, rabbit=None):
    main.app.state.db_pool = Pool(conn)
    main.app.state.rmq_connection = rabbit or Rabbit()


ENDPOINTS = [
    ("post", "/auth/login", {"json": {"username": "a", "password": "b"}}),
    ("post", "/products", {"json": PRODUCT}),
    ("get", "/products", {}),
    ("get", "/products/A", {}),
    ("put", "/products/A", {"json": UPDATE}),
    ("delete", "/products/A", {}),
    ("post", "/stock/in", {"json": {"sku": "A", "quantity": 1}}),
    ("post", "/stock/out", {"json": {"sku": "A", "quantity": 1}}),
    ("post", "/purchase-orders", {"json": {"sku": "A", "quantity": 1}}),
    ("get", "/purchase-orders", {}),
    ("post", "/purchase-orders/1/approve", {}),
    ("post", "/purchase-orders/1/reject", {}),
    ("post", "/purchase-orders/1/receive", {}),
    ("get", "/alerts", {}),
    ("get", "/audit-logs", {}),
    ("post", "/sales/upload", {"files": CSV}),
    ("post", "/forecasts", {"json": {"sku": "A"}}),
    ("get", f"/forecasts/{uuid.uuid4()}", {}),
]


@pytest.mark.parametrize("method,path,kwargs", ENDPOINTS)
def test_database_down_returns_503(method, path, kwargs):
    use(Conn(OSError("db down")))
    response = getattr(client, method)(path, headers=AUTH, **kwargs)
    assert response.status_code == 503


def test_malformed_login_json_returns_400():
    response = client.post(
        "/auth/login",
        content="abc",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid JSON"}


def test_login_missing_fields_remains_422():
    response = client.post("/auth/login", json={"username": "manager1"})
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["put", "delete"])
def test_audit_logs_are_read_only(method):
    response = getattr(client, method)("/audit-logs/1", headers=AUTH)
    assert response.status_code == 405


@pytest.mark.parametrize("method,path,kwargs,expected", [
    ("get", "/products/A", {}, 404),
    ("put", "/products/A", {"json": UPDATE}, 404),
    ("delete", "/products/A", {}, 404),
    ("post", "/stock/in", {"json": {"sku": "A", "quantity": 1}}, 404),
    ("post", "/purchase-orders", {"json": {"sku": "A", "quantity": 1}}, 404),
    ("post", "/purchase-orders/1/approve", {}, 404),
    ("post", "/purchase-orders/1/receive", {}, 404),
    ("get", f"/forecasts/{uuid.uuid4()}", {}, 404),
])
def test_missing_object(method, path, kwargs, expected):
    use(Conn(None))
    assert getattr(client, method)(path, headers=AUTH, **kwargs).status_code == expected


@pytest.mark.parametrize("path,body", [
    ("/products", {**PRODUCT, "sku": " "}),
    ("/products", {**PRODUCT, "sku": "x" * 31}),
    ("/products", {**PRODUCT, "name": "x" * 101}),
    ("/purchase-orders", {"sku": " ", "quantity": 1}),
    ("/forecasts", {"sku": " "}),
])
def test_invalid_input_422(path, body):
    use(Conn())
    assert client.post(path, headers=AUTH, json=body).status_code == 422


def test_delete_product_with_history_409():
    use(Conn(asyncpg.ForeignKeyViolationError("fk")))
    assert client.delete("/products/A", headers=AUTH).status_code == 409


def test_search_products():
    use(Conn([PRODUCT]))
    assert client.get("/products?q=ga", headers=AUTH).json()[0]["sku"] == "A"


def test_order_list_filter_and_bad_status():
    use(Conn([]))
    assert client.get("/purchase-orders?status=CHO_DUYET", headers=AUTH).status_code == 200
    assert client.get("/purchase-orders?status=SAI", headers=AUTH).status_code == 422


def test_audit_and_alerts_serialize():
    use(Conn([dict(id=1, username="u", action="A", target="t", created_at=NOW.replace(tzinfo=None))]))
    assert client.get("/audit-logs", headers=AUTH).json()[0]["created_at"].endswith("Z")
    use(Conn([dict(sku="A", name="n", stock=1, min_stock=5)]))
    assert client.get("/alerts", headers=AUTH).json()[0]["sku"] == "A"


def test_upload_not_utf8_and_header_only():
    use(Conn([{"sku": "A"}]))
    bad = {"file": ("s.csv", b"\xff\xfe\x00", "text/csv")}
    assert client.post("/sales/upload", headers=AUTH, files=bad).status_code == 422
    empty = {"file": ("s.csv", b"sku,date,quantity\n", "text/csv")}
    assert client.post("/sales/upload", headers=AUTH, files=empty).status_code in (201, 422)


def _four_weeks():
    return [{"weekly_qty": 10}] * 4


@pytest.mark.parametrize("extra", [(), (OSError("db down"),)])
def test_forecast_publish_failure_503(extra):
    use(Conn({"sku": "A"}, _four_weeks(), None, None, *extra), Rabbit(RuntimeError("closed")))
    assert client.post("/forecasts", headers=AUTH, json={"sku": "A"}).status_code == 503


def test_forecast_log_failure_still_202():
    use(Conn({"sku": "A"}, _four_weeks(), None, None, OSError("log")))
    assert client.post("/forecasts", headers=AUTH, json={"sku": "A"}).status_code == 202


@pytest.mark.parametrize("raw,parsed", [(None, None), ('{"a": 1}', {"a": 1}), ("text", "text")])
def test_forecast_result_parsing(raw, parsed):
    use(Conn(dict(job_id="1", status="completed", result=raw, error_message=None)))
    assert client.get(f"/forecasts/{uuid.uuid4()}", headers=AUTH).json()["result"] == parsed


@pytest.mark.parametrize("header", ["Bearer abc", "Basic abc"])
def test_bad_token_401(header):
    assert client.get("/products", headers={"Authorization": header}).status_code == 401
