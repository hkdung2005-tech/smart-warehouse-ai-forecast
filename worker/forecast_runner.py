"""Forecast job execution helper for the RabbitMQ worker (SCRUM-50)."""

from __future__ import annotations

import json
from typing import Callable

from core.forecast import InsufficientDataError, forecast_next_week, suggested_qty
from worker import database
from worker.gemini_client import generate


class ForecastInputError(ValueError):
    """Permanent forecast input error (missing product or insufficient sales data)."""


def parse_forecast_sku(payload: str) -> str | None:
    """Return SKU if payload is a Phase 2 forecast JSON object, else None."""
    stripped = payload.strip()
    if not stripped.startswith("{"):
        return None
    try:
        data = json.loads(stripped)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    job_type = data.get("type")
    if job_type is not None and job_type != "forecast":
        return None
    sku = data.get("sku")
    if isinstance(sku, str) and sku.strip():
        return sku.strip()
    return None


def build_explanation_prompt(
    *,
    sku: str,
    name: str,
    forecast_qty: int,
    suggested_reorder: int,
    stock: int,
    min_stock: int,
) -> str:
    """Build prompt asking Gemini to explain the computed forecast in Vietnamese."""
    return (
        f"Sản phẩm {name} ({sku}) hiện tồn {stock}, ngưỡng tối thiểu {min_stock}. "
        f"Dự báo nhu cầu tuần tới là {forecast_qty}, số lượng nên nhập là {suggested_reorder}. "
        "Hãy viết một câu ngắn gọn giải thích kết quả dự báo này bằng tiếng Việt."
    )


def run_forecast_job(
    sku: str,
    *,
    rate_limiter: Callable[[], None] | None = None,
) -> str:
    """Fetch sales_data, compute forecast via core.forecast, call Gemini, and return JSON string."""
    product = database.get_product_stock_info(sku)
    if product is None:
        raise ForecastInputError(f"Product {sku} not found")

    weekly_sales = database.get_weekly_sales(sku)
    try:
        forecast_qty = forecast_next_week(weekly_sales)
    except InsufficientDataError as exc:
        raise ForecastInputError(str(exc)) from exc

    reorder_qty = suggested_qty(forecast_qty, product["min_stock"], product["stock"])

    if rate_limiter is not None:
        rate_limiter()

    prompt = build_explanation_prompt(
        sku=sku,
        name=product["name"],
        forecast_qty=forecast_qty,
        suggested_reorder=reorder_qty,
        stock=product["stock"],
        min_stock=product["min_stock"],
    )
    explanation = generate(prompt)

    return json.dumps(
        {
            "sku": sku,
            "forecast_qty": forecast_qty,
            "suggested_qty": reorder_qty,
            "explanation": explanation,
        },
        ensure_ascii=False,
    )
