"""Low-stock alerts router (SCRUM-53)."""

from __future__ import annotations

from fastapi import APIRouter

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
