"""Products CRUD router (SCRUM-46)."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field, StrictInt, field_validator

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.products")

router = APIRouter(prefix="/products", tags=["products"])


def _strip_non_empty(value: str, max_len: int, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must be at most {max_len} characters")
    return cleaned


class ProductCreateRequest(BaseModel):
    """Payload for POST /products."""

    sku: str
    name: str
    stock: Annotated[StrictInt, Field(ge=0)]
    min_stock: Annotated[StrictInt, Field(ge=0)]
    unit_price: Annotated[StrictInt, Field(gt=0)]

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value: str) -> str:
        return _strip_non_empty(value, 30, "sku")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_empty(value, 100, "name")


class ProductUpdateRequest(BaseModel):
    """Payload for PUT /products/{sku} (cannot change SKU or stock directly)."""

    name: str
    min_stock: Annotated[StrictInt, Field(ge=0)]
    unit_price: Annotated[StrictInt, Field(gt=0)]

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_empty(value, 100, "name")


def _serialize_product(row) -> dict:
    return {
        "sku": row["sku"],
        "name": row["name"],
        "stock": row["stock"],
        "min_stock": row["min_stock"],
        "unit_price": row["unit_price"],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreateRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Create a new product and record audit log."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    INSERT INTO products (sku, name, stock, min_stock, unit_price)
                    VALUES ($1, $2, $3, $4, $5)
                    RETURNING sku, name, stock, min_stock, unit_price
                    """,
                    body.sku,
                    body.name,
                    body.stock,
                    body.min_stock,
                    body.unit_price,
                )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, 'PRODUCT_CREATE', $2, $3)
                    """,
                    current_user["username"],
                    body.sku,
                    f"Created product {body.name} (stock={body.stock}, min_stock={body.min_stock}, unit_price={body.unit_price})",
                )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU already exists",
        )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error creating product %s", body.sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return _serialize_product(row)


@router.get("")
async def list_products(
    request: Request,
    q: str | None = Query(default=None),
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """List all products, optionally filtered by SKU or name (?q=)."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            if q and q.strip():
                pattern = f"%{q.strip()}%"
                rows = await conn.fetch(
                    """
                    SELECT sku, name, stock, min_stock, unit_price
                    FROM products
                    WHERE sku ILIKE $1 OR name ILIKE $1
                    ORDER BY sku ASC
                    """,
                    pattern,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT sku, name, stock, min_stock, unit_price
                    FROM products
                    ORDER BY sku ASC
                    """
                )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error listing products")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return [_serialize_product(row) for row in rows]


@router.get("/{sku}")
async def get_product(
    sku: str,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Get a single product by SKU."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT sku, name, stock, min_stock, unit_price
                FROM products
                WHERE sku = $1
                """,
                sku,
            )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error retrieving product %s", sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )
    return _serialize_product(row)


@router.put("/{sku}")
async def update_product(
    sku: str,
    body: ProductUpdateRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Update product name, min_stock, and unit_price (not SKU or stock)."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    UPDATE products
                    SET name = $1,
                        min_stock = $2,
                        unit_price = $3,
                        updated_at = NOW()
                    WHERE sku = $4
                    RETURNING sku, name, stock, min_stock, unit_price
                    """,
                    body.name,
                    body.min_stock,
                    body.unit_price,
                    sku,
                )
                if row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, 'PRODUCT_UPDATE', $2, $3)
                    """,
                    current_user["username"],
                    sku,
                    f"Updated product {body.name} (min_stock={body.min_stock}, unit_price={body.unit_price})",
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error updating product %s", sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return _serialize_product(row)


@router.delete("/{sku}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    sku: str,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Delete a product (QUAN_LY only); reject 409 if it has stock movements or orders."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                deleted_sku = await conn.fetchval(
                    """
                    DELETE FROM products
                    WHERE sku = $1
                    RETURNING sku
                    """,
                    sku,
                )
                if deleted_sku is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, 'PRODUCT_DELETE', $2, 'Deleted product')
                    """,
                    current_user["username"],
                    sku,
                )
    except HTTPException:
        raise
    except asyncpg.ForeignKeyViolationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product has related stock movements or purchase orders",
        )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error deleting product %s", sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
