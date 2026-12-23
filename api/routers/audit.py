"""Audit logs router (SCRUM-54)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status

try:
    from api.dependencies import require_roles
except ImportError:  # running with /app as working directory
    from dependencies import require_roles

logger = logging.getLogger("warehouse.api.audit")

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


def _format_ts(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


def _serialize_audit_log(row) -> dict:
    return {
        "id": row["id"],
        "user": row["username"],
        "action": row["action"],
        "target": row["target"],
        "created_at": _format_ts(row["created_at"]),
    }


@router.get("")
async def list_audit_logs(
    request: Request,
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Return audit logs newest first (QUAN_LY only)."""
    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, username, action, target, created_at
                FROM audit_logs
                ORDER BY created_at DESC, id DESC
                """
            )
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error retrieving audit logs")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return [_serialize_audit_log(row) for row in rows]


@router.api_route(
    "/{audit_log_id}",
    methods=["PUT", "DELETE"],
    include_in_schema=False,
    dependencies=[Depends(require_roles("QUAN_LY"))],
)
async def reject_audit_log_mutation(audit_log_id: str):
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Audit logs are read-only",
    )
