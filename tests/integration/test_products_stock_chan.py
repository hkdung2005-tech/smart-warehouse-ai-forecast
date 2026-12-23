"""Integration tests for Chấn's product deletion and stock movement cases."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

from api.routers.auth import router as auth_router
from api.routers.products import router as products_router
from api.routers.stock import router as stock_router

ROOT_DIR = Path(__file__).resolve().parents[2]
INIT_SQL = (ROOT_DIR / "db" / "init.sql").read_text(encoding="utf-8")
TEST_JWT_SECRET = "integration-test-secret-long-enough"


@pytest.fixture(scope="session")
def postgres_url():
    with PostgresContainer(
        "postgres:15-alpine",
        username="warehouse_test",
        password="warehouse_test",
        dbname="warehouse_test",
        driver=None,
    ) as postgres:
        yield postgres.get_connection_url()


@pytest.fixture
def api_client(postgres_url, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_JWT_SECRET)

    @asynccontextmanager
    async def lifespan(app):
        app.state.db_pool = await asyncpg.create_pool(postgres_url)
        async with app.state.db_pool.acquire() as connection:
            await connection.execute(INIT_SQL)
        yield
        await app.state.db_pool.close()

    app = FastAPI(lifespan=lifespan)
    app.include_router(auth_router)
    app.include_router(products_router)
    app.include_router(stock_router)

    with TestClient(app) as client:
        yield client


@pytest.fixture
def manager_headers(api_client):
    response = api_client.post(
        "/auth/login",
        json={"username": "manager1", "password": "Manager@123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def create_product(client: TestClient, headers: dict[str, str], stock: int = 10) -> str:
    sku = f"IT-{uuid4().hex[:12]}"
    response = client.post(
        "/products",
        json={
            "sku": sku,
            "name": "Integration test product",
            "stock": stock,
            "min_stock": 0,
            "unit_price": 100,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return sku


def test_stock_in_increases_product_stock(api_client, manager_headers):
    sku = create_product(api_client, manager_headers)

    response = api_client.post(
        "/stock/in",
        json={"sku": sku, "quantity": 3},
        headers=manager_headers,
    )

    assert response.status_code == 201
    assert response.json() == {"sku": sku, "stock": 13}
    product = api_client.get(f"/products/{sku}", headers=manager_headers)
    assert product.status_code == 200
    assert product.json()["stock"] == 13


@pytest.mark.parametrize(
    ("quantity", "expected_status", "expected_stock"),
    [(9, 201, 1), (10, 201, 0), (11, 409, 10)],
)
def test_stock_out_boundary_quantities(
    api_client,
    manager_headers,
    quantity,
    expected_status,
    expected_stock,
):
    sku = create_product(api_client, manager_headers)

    response = api_client.post(
        "/stock/out",
        json={"sku": sku, "quantity": quantity},
        headers=manager_headers,
    )

    assert response.status_code == expected_status
    if expected_status == 409:
        assert response.json() == {"detail": "Insufficient stock"}
    else:
        assert response.json() == {"sku": sku, "stock": expected_stock}

    product = api_client.get(f"/products/{sku}", headers=manager_headers)
    assert product.status_code == 200
    assert product.json()["stock"] == expected_stock


def test_manager_can_delete_unused_product(api_client, manager_headers):
    sku = create_product(api_client, manager_headers)

    response = api_client.delete(f"/products/{sku}", headers=manager_headers)

    assert response.status_code == 204
    product = api_client.get(f"/products/{sku}", headers=manager_headers)
    assert product.status_code == 404
