from contextlib import contextmanager

import psycopg

from worker.config import DATABASE_URL


@contextmanager
def connection():
    with psycopg.connect(DATABASE_URL) as conn:
        yield conn


def get_status(job_id: str):
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT status FROM jobs WHERE job_id = %s", (job_id,))
        row = cur.fetchone()
        return row[0] if row else None


def can_redrive_from_dlq(job_id: str) -> bool:
    """Return whether the failed job's latest event proves it was sent to the DLQ."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT j.status = 'failed'
                   AND (
                       SELECT l.event
                       FROM job_logs AS l
                       WHERE l.job_id = j.job_id
                       ORDER BY l.log_id DESC
                       LIMIT 1
                   ) = 'moved_to_dlq'
            FROM jobs AS j
            WHERE j.job_id = %s
            """,
            (job_id,),
        )
        row = cur.fetchone()
        return bool(row and row[0])


def update_job(job_id: str, status: str, *, result=None, error=None, retry_count=None, event: str):
    with connection() as conn, conn.cursor() as cur:
        assignments = ["status = %s", "updated_at = CURRENT_TIMESTAMP"]
        values = [status]
        if result is not None:
            assignments.append("result = %s")
            values.append(result)
        if error is not None or status in ("completed", "processing", "retrying"):
            assignments.append("error_message = %s")
            values.append(error)
        if retry_count is not None:
            assignments.append("retry_count = %s")
            values.append(retry_count)
        values.append(job_id)
        cur.execute(f"UPDATE jobs SET {', '.join(assignments)} WHERE job_id = %s", values)
        if cur.rowcount == 0:
            raise LookupError(f"job {job_id} does not exist")
        cur.execute("INSERT INTO job_logs (job_id, event, created_at) VALUES (%s, %s, CURRENT_TIMESTAMP)", (job_id, event))


def get_product_stock_info(sku: str) -> dict | None:
    """Return stock and min_stock for a product SKU, or None if not found."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT sku, name, stock, min_stock FROM products WHERE sku = %s",
            (sku,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {
            "sku": row[0],
            "name": row[1],
            "stock": row[2],
            "min_stock": row[3],
        }


def get_weekly_sales(sku: str) -> list[int]:
    """Return weekly total sales quantities ordered from oldest week to most recent."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(SUM(quantity), 0)::INTEGER AS weekly_qty
            FROM sales_data
            WHERE sku = %s
            GROUP BY DATE_TRUNC('week', sale_date)
            ORDER BY DATE_TRUNC('week', sale_date) ASC
            """,
            (sku,),
        )
        return [row[0] for row in cur.fetchall()]

