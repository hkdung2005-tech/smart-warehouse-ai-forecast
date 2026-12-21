"""Forecasts async job router (SCRUM-58)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid

import aio_pika
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, field_validator

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.forecasts")

router = APIRouter(prefix="/forecasts", tags=["forecasts"])

WEEKLY_SALES_QUERY = """
WITH bounds AS (
    SELECT DATE_TRUNC('week', MIN(sale_date))::DATE AS min_week,
           DATE_TRUNC('week', MAX(sale_date))::DATE AS max_week
    FROM sales_data
    WHERE sku = $1
),
weeks AS (
    SELECT generate_series(min_week, max_week, INTERVAL '1 week')::DATE AS week_start
    FROM bounds
    WHERE min_week IS NOT NULL
),
weekly_totals AS (
    SELECT DATE_TRUNC('week', sale_date)::DATE AS week_start,
           SUM(quantity)::INTEGER AS qty
    FROM sales_data
    WHERE sku = $1
    GROUP BY 1
)
SELECT COALESCE(wt.qty, 0)::INTEGER AS weekly_qty
FROM weeks w
LEFT JOIN weekly_totals wt ON wt.week_start = w.week_start
ORDER BY w.week_start ASC
""".strip()


class ForecastCreateRequest(BaseModel):
    """Payload for POST /forecasts."""

    sku: str

    @field_validator("sku")
    @classmethod
    def sku_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("sku must not be empty")
        return cleaned


def _get_min_weeks() -> int:
    return int(os.getenv("FORECAST_MIN_WEEKS", "4"))


def _get_main_queue() -> str:
    return os.getenv("MAIN_QUEUE", "jobs")


def _parse_result(raw_result: str | None):
    if raw_result is None:
        return None
    try:
        return json.loads(raw_result)
    except (ValueError, TypeError):
        return raw_result


async def _record_publish_failure(db_pool, job_id: uuid.UUID) -> None:
    try:
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'failed',
                        error_message = 'Publish to queue failed',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE job_id = $1
                    """,
                    job_id,
                )
                await conn.execute(
                    """
                    INSERT INTO job_logs (job_id, event, created_at)
                    VALUES ($1, 'publish_failed', CURRENT_TIMESTAMP)
                    """,
                    job_id,
                )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Could not record publish failure for forecast job %s", job_id)
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Service unavailable",
    )


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_forecast_job(
    body: ForecastCreateRequest,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Validate SKU and sales history, create forecast job, and publish to RabbitMQ."""
    db_pool = request.app.state.db_pool
    min_weeks = _get_min_weeks()

    try:
        async with db_pool.acquire() as conn:
            product_row = await conn.fetchrow(
                "SELECT sku FROM products WHERE sku = $1",
                body.sku,
            )
            if product_row is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Product not found",
                )

            weekly_rows = await conn.fetch(WEEKLY_SALES_QUERY, body.sku)
            if len(weekly_rows) < min_weeks:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Insufficient data",
                )

            job_id = uuid.uuid4()
            payload_str = json.dumps({"type": "forecast", "sku": body.sku})

            async with conn.transaction():
                await conn.execute(
                    """
                    INSERT INTO jobs (job_id, payload, status, retry_count)
                    VALUES ($1, $2, 'pending', 0)
                    """,
                    job_id,
                    payload_str,
                )
                await conn.execute(
                    """
                    INSERT INTO job_logs (job_id, event, created_at)
                    VALUES ($1, 'created', CURRENT_TIMESTAMP)
                    """,
                    job_id,
                )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error creating forecast job for %s", body.sku)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    message = aio_pika.Message(
        body=json.dumps(
            {"job_id": str(job_id), "payload": payload_str, "retry_count": 0},
            ensure_ascii=False,
        ).encode("utf-8"),
        content_type="application/json",
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
    )

    try:
        async with request.app.state.rmq_connection.channel(
            publisher_confirms=True
        ) as channel:
            await channel.default_exchange.publish(
                message,
                routing_key=_get_main_queue(),
                mandatory=True,
            )
    except (
        aio_pika.exceptions.AMQPException,
        aio_pika.exceptions.ChannelInvalidStateError,
        OSError,
        asyncio.TimeoutError,
        RuntimeError,
    ):
        logger.exception("Could not publish forecast job %s to RabbitMQ", job_id)
        await _record_publish_failure(db_pool, job_id)

    try:
        async with db_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO job_logs (job_id, event, created_at)
                VALUES ($1, 'published', CURRENT_TIMESTAMP)
                """,
                job_id,
            )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception(
            "Forecast job %s was published, but its published event could not be recorded",
            job_id,
        )

    return {
        "job_id": job_id,
        "status": "pending",
    }


@router.get("/{job_id}")
async def get_forecast_job(
    job_id: uuid.UUID,
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Retrieve status and parsed forecast result for a job (Manager only)."""
    try:
        async with request.app.state.db_pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT job_id, status, result, error_message
                FROM jobs
                WHERE job_id = $1
                """,
                job_id,
            )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Could not retrieve forecast job %s", job_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return {
        "job_id": row["job_id"],
        "status": row["status"],
        "result": _parse_result(row["result"]),
        "error_message": row["error_message"],
    }
