"""Low-stock alerts router (SCRUM-53)."""

from __future__ import annotations

import asyncio
import logging

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.alerts")

router = APIRouter(prefix="/alerts", tags=["alerts"])


def is_low_stock(stock: int, min_stock: int) -> bool:
    """Return True when product stock is at or below its minimum threshold."""
    return stock <= min_stock


def _serialize_alert(row) -> dict:
    return {
        "sku": row["sku"],
        "name": row["name"],
        "stock": row["stock"],
        "min_stock": row["min_stock"],
    }


@router.get("")
async def list_low_stock_alerts(
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Return products with stock <= min_stock."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT sku, name, stock, min_stock
                FROM products
                WHERE stock <= min_stock
                ORDER BY (min_stock - stock) DESC, sku ASC
                """
            )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error retrieving low-stock alerts")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return [_serialize_alert(row) for row in rows if is_low_stock(row["stock"], row["min_stock"])]
