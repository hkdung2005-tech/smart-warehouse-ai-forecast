"""Sales CSV upload router (SCRUM-48)."""

from __future__ import annotations

import asyncio
import logging

import asyncpg
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse

try:
    from api.dependencies import require_roles
    from core.sales_csv import SalesCsvError, parse_sales_csv
except ImportError:  # running with /app as working directory
    from dependencies import require_roles
    from core.sales_csv import SalesCsvError, parse_sales_csv

logger = logging.getLogger("warehouse.api.sales")

router = APIRouter(prefix="/sales", tags=["sales"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_sales_csv(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles("QUAN_LY")),
):
    """Upload and import a sales history CSV file (Manager only)."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File must be a .csv",
        )

    raw_bytes = await file.read()
    try:
        csv_content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File must be UTF-8 encoded",
        )

    db_pool = request.app.state.db_pool
    try:
        async with db_pool.acquire() as conn:
            product_rows = await conn.fetch("SELECT sku FROM products")
            valid_skus = {row["sku"] for row in product_rows}

            try:
                parsed_rows = parse_sales_csv(csv_content, valid_skus)
            except SalesCsvError as exc:
                if exc.rows:
                    return JSONResponse(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        content={"detail": "Invalid rows", "rows": exc.rows},
                    )
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=exc.detail,
                )

            async with conn.transaction():
                for row in parsed_rows:
                    await conn.execute(
                        """
                        INSERT INTO sales_data (sku, sale_date, quantity)
                        VALUES ($1, $2, $3)
                        """,
                        row["sku"],
                        row["date"],
                        row["quantity"],
                    )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error uploading sales CSV by %s", current_user["username"])
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    return {"rows_imported": len(parsed_rows)}
