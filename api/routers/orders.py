"""Purchase orders router (SCRUM-52)."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Annotated

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, StrictInt, field_validator

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.orders")

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])

VALID_ORDER_STATUSES = ("CHO_DUYET", "DA_DUYET", "TU_CHOI", "DA_NHAP")


class OrderPermissionError(Exception):
    """Raised when the user's role is not allowed to perform the order action."""


class OrderStateConflictError(Exception):
    """Raised when the order's current status does not allow the requested transition."""


def get_approval_threshold() -> int:
    """Return order value threshold requiring manager approval."""
    return int(os.getenv("APPROVAL_THRESHOLD", "10000000"))


def compute_initial_order_status(total_value: int, threshold: int | None = None) -> str:
    """Return CHO_DUYET if total_value >= threshold, else auto-approve as DA_DUYET."""
    limit = get_approval_threshold() if threshold is None else threshold
    return "CHO_DUYET" if total_value >= limit else "DA_DUYET"


def validate_order_transition(current_status: str, action: str, role: str) -> str:
    """Validate (role x current_status x action) decision table and return next status."""
    if action in ("approve", "reject"):
        if role != "QUAN_LY":
            raise OrderPermissionError("Only manager can approve or reject orders")
        if current_status != "CHO_DUYET":
            raise OrderStateConflictError(
                f"Order in status '{current_status}' cannot be {action}d"
            )
        return "DA_DUYET" if action == "approve" else "TU_CHOI"

    if action == "receive":
        if role not in ("QUAN_LY", "NHAN_VIEN"):
            raise OrderPermissionError("Forbidden")
        if current_status != "DA_DUYET":
            raise OrderStateConflictError(
                f"Order in status '{current_status}' cannot be received"
            )
        return "DA_NHAP"

    raise ValueError(f"Unsupported order action: {action}")


def _format_ts(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


class PurchaseOrderCreateRequest(BaseModel):
    """Payload for POST /purchase-orders."""

    sku: str
    quantity: Annotated[StrictInt, Field(gt=0)]

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("sku must not be empty")
        return cleaned


def _serialize_order(row) -> dict:
    return {
        "id": row["id"],
        "sku": row["sku"],
        "quantity": row["quantity"],
        "unit_price": row["unit_price"],
        "total_value": row["total_value"],
        "status": row["status"],
        "created_by": row["created_by"],
        "approved_by": row["approved_by"],
        "created_at": _format_ts(row["created_at"]),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_purchase_order(
    body: PurchaseOrderCreateRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Create a purchase order; auto-approve if total_value < APPROVAL_THRESHOLD."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                product = await conn.fetchrow(
                    "SELECT sku, unit_price FROM products WHERE sku = $1",
                    body.sku,
                )
                if product is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )

                unit_price = product["unit_price"]
                total_value = body.quantity * unit_price
                initial_status = compute_initial_order_status(total_value)

                order_row = await conn.fetchrow(
                    """
                    INSERT INTO purchase_orders (
                        sku, quantity, unit_price, total_value, status, created_by
                    )
                    VALUES ($1, $2, $3, $4, $5, $6)
                    RETURNING id, sku, quantity, unit_price, total_value, status
                    """,
                    body.sku,
                    body.quantity,
                    unit_price,
                    total_value,
                    initial_status,
                    current_user["username"],
                )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, 'ORDER_CREATE', $2, $3)
                    """,
                    current_user["username"],
                    str(order_row["id"]),
                    f"Created PO for {body.sku} qty={body.quantity} total={total_value} status={initial_status}",
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error creating purchase order for sku=%s", body.sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return {
        "id": order_row["id"],
        "sku": order_row["sku"],
        "quantity": order_row["quantity"],
        "unit_price": order_row["unit_price"],
        "total_value": order_row["total_value"],
        "status": order_row["status"],
    }


@router.get("")
async def list_purchase_orders(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """List purchase orders, optionally filtered by ?status=."""
    if status_filter is not None and status_filter not in VALID_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status filter. Must be one of {', '.join(VALID_ORDER_STATUSES)}",
        )

    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            if status_filter is not None:
                rows = await conn.fetch(
                    """
                    SELECT id, sku, quantity, unit_price, total_value, status,
                           created_by, approved_by, created_at
                    FROM purchase_orders
                    WHERE status = $1
                    ORDER BY created_at DESC, id DESC
                    """,
                    status_filter,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT id, sku, quantity, unit_price, total_value, status,
                           created_by, approved_by, created_at
                    FROM purchase_orders
                    ORDER BY created_at DESC, id DESC
                    """
                )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error listing purchase orders")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return [_serialize_order(row) for row in rows]


async def _transition_order_decision(
    *,
    order_id: int,
    action: str,
    audit_action: str,
    db_pool,
    current_user: dict,
) -> dict:
    """Approve or reject a CHO_DUYET purchase order."""
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    SELECT id, sku, quantity, unit_price, total_value, status
                    FROM purchase_orders
                    WHERE id = $1
                    FOR UPDATE
                    """,
                    order_id,
                )
                if row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Purchase order not found",
                    )

                try:
                    new_status = validate_order_transition(
                        row["status"], action, current_user["role"]
                    )
                except OrderPermissionError as exc:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
                except OrderStateConflictError as exc:
                    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

                updated = await conn.fetchrow(
                    """
                    UPDATE purchase_orders
                    SET status = $1,
                        approved_by = $2,
                        updated_at = NOW()
                    WHERE id = $3
                    RETURNING id, sku, quantity, unit_price, total_value, status, approved_by
                    """,
                    new_status,
                    current_user["username"],
                    order_id,
                )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, $2, $3, $4)
                    """,
                    current_user["username"],
                    audit_action,
                    str(order_id),
                    f"Transitioned order #{order_id} from {row['status']} to {new_status}",
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error during %s for order_id=%s", action, order_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return {
        "id": updated["id"],
        "sku": updated["sku"],
        "quantity": updated["quantity"],
        "total_value": updated["total_value"],
        "status": updated["status"],
        "approved_by": updated["approved_by"],
    }


@router.post("/{order_id}/approve")
async def approve_purchase_order(
    order_id: int,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Approve a CHO_DUYET purchase order (QUAN_LY only)."""
    return await _transition_order_decision(
        order_id=order_id,
        action="approve",
        audit_action="ORDER_APPROVE",
        db_pool=request.app.state.db_pool,
        current_user=current_user,
    )


@router.post("/{order_id}/reject")
async def reject_purchase_order(
    order_id: int,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Reject a CHO_DUYET purchase order (QUAN_LY only)."""
    return await _transition_order_decision(
        order_id=order_id,
        action="reject",
        audit_action="ORDER_REJECT",
        db_pool=request.app.state.db_pool,
        current_user=current_user,
    )


@router.post("/{order_id}/receive")
async def receive_purchase_order(
    order_id: int,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY", "NHAN_VIEN")),
):
    """Confirm receipt of a DA_DUYET purchase order and increase product stock."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                order_row = await conn.fetchrow(
                    """
                    SELECT id, sku, quantity, status
                    FROM purchase_orders
                    WHERE id = $1
                    FOR UPDATE
                    """,
                    order_id,
                )
                if order_row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Purchase order not found",
                    )

                try:
                    new_status = validate_order_transition(
                        order_row["status"], "receive", current_user["role"]
                    )
                except OrderStateConflictError as exc:
                    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

                product_row = await conn.fetchrow(
                    """
                    SELECT sku, stock
                    FROM products
                    WHERE sku = $1
                    FOR UPDATE
                    """,
                    order_row["sku"],
                )
                if product_row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )

                new_stock = product_row["stock"] + order_row["quantity"]
                await conn.execute(
                    """
                    UPDATE products
                    SET stock = $1,
                        updated_at = NOW()
                    WHERE sku = $2
                    """,
                    new_stock,
                    order_row["sku"],
                )
                await conn.execute(
                    """
                    INSERT INTO stock_movements (sku, movement_type, quantity, created_by, note)
                    VALUES ($1, 'IN', $2, $3, $4)
                    """,
                    order_row["sku"],
                    order_row["quantity"],
                    current_user["username"],
                    f"Purchase order #{order_id}",
                )
                await conn.execute(
                    """
                    UPDATE purchase_orders
                    SET status = $1,
                        updated_at = NOW()
                    WHERE id = $2
                    """,
                    new_status,
                    order_id,
                )
                await conn.execute(
                    """
                    INSERT INTO audit_logs (username, action, target, detail)
                    VALUES ($1, 'ORDER_RECEIVE', $2, $3)
                    """,
                    current_user["username"],
                    str(order_id),
                    f"Received PO #{order_id} ({order_row['sku']} +{order_row['quantity']}, stock={new_stock})",
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error receiving order_id=%s", order_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return {
        "id": order_row["id"],
        "sku": order_row["sku"],
        "quantity": order_row["quantity"],
        "status": new_status,
        "stock": new_stock,
    }
