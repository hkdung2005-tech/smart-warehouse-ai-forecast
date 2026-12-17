"""Stock movements router (SCRUM-47): POST /stock/in and POST /stock/out."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, StrictInt, field_validator

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.stock")

router = APIRouter(prefix="/stock", tags=["stock"])


class InsufficientStockError(ValueError):
    """Raised when stock-out quantity exceeds available stock."""


def compute_stock_after_out(current_stock: int, quantity: int) -> int:
    """Compute resulting stock after stock-out, raising InsufficientStockError if > current_stock."""
    if quantity <= 0:
        raise ValueError("quantity must be greater than 0")
    if quantity > current_stock:
        raise InsufficientStockError("Insufficient stock")
    return current_stock - quantity


def compute_stock_change(current_stock: int, quantity: int, movement_type: str) -> int:
    """Compute resulting stock for IN or OUT movement."""
    if quantity <= 0:
        raise ValueError("quantity must be greater than 0")
    if movement_type == "IN":
        return current_stock + quantity
    if movement_type == "OUT":
        return compute_stock_after_out(current_stock, quantity)
    raise ValueError(f"Unsupported movement_type: {movement_type}")


class StockMovementRequest(BaseModel):
    """Payload for POST /stock/in and POST /stock/out."""

    sku: str
    quantity: Annotated[StrictInt, Field(gt=0)]

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("sku must not be empty")
        return cleaned


async def _process_stock_movement(
    *,
    db_pool,
    sku: str,
    quantity: int,
    movement_type: str,
    audit_action: str,
    username: str,
) -> dict:
    """Update product stock, insert stock_movements, and record audit_logs in one transaction."""
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    SELECT sku, stock
                    FROM products
                    WHERE sku = $1
                    FOR UPDATE
                    """,
                    sku,
                )
                if row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )

                try:
                    new_stock = compute_stock_change(row["stock"], quantity, movement_type)
                except InsufficientStockError:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Insufficient stock",
                    )

                await conn.execute(
                    """
                    UPDATE products
                    SET stock = $1,
                        updated_at = NOW()
                    WHERE sku = $2
                    """,
                    new_stock,
                    sku,
                )
                await conn.execute(
                    """
                    INSERT INTO stock_movements (sku, movement_type, quantity, created_by)
                    VALUES ($1, $2, $3, $4)
                    """,
                    sku,
                    movement_type,
                    quantity,
                    username,
                )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, $2, $3, $4)
                    """,
                    username,
                    audit_action,
                    sku,
                    f"{movement_type} {quantity} (stock: {row['stock']} -> {new_stock})",
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error processing %s for sku=%s", audit_action, sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return {"sku": sku, "stock": new_stock}


@router.post("/in", status_code=status.HTTP_201_CREATED)
async def stock_in(
    body: StockMovementRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Record a stock-in movement and increase product stock atomically."""
    return await _process_stock_movement(
        db_pool=request.app.state.db_pool,
        sku=body.sku,
        quantity=body.quantity,
        movement_type="IN",
        audit_action="STOCK_IN",
        username=current_user["username"],
    )


@router.post("/out", status_code=status.HTTP_201_CREATED)
async def stock_out(
    body: StockMovementRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Record a stock-out movement and decrease product stock atomically."""
    return await _process_stock_movement(
        db_pool=request.app.state.db_pool,
        sku=body.sku,
        quantity=body.quantity,
        movement_type="OUT",
        audit_action="STOCK_OUT",
        username=current_user["username"],
    )
