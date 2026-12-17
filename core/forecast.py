import math
import os


class InsufficientDataError(Exception):
    """Raised when weekly sales history has fewer weeks than required."""


def forecast_next_week(weekly_sales: list[int]) -> int:
    """Forecast next week's sales as ceil(average of the last N weeks)."""
    min_weeks = int(os.getenv("FORECAST_MIN_WEEKS", "4"))
    if min_weeks < 1:
        raise ValueError("FORECAST_MIN_WEEKS must be >= 1")
    if len(weekly_sales) < min_weeks:
        raise InsufficientDataError(
            f"Need at least {min_weeks} weeks of sales data, got {len(weekly_sales)}"
        )
    recent_sales = weekly_sales[-min_weeks:]
    return math.ceil(sum(recent_sales) / min_weeks)


def suggested_qty(forecast: int, min_stock: int, stock: int) -> int:
    """Return recommended reorder quantity: max(0, forecast + min_stock - stock)."""
    return max(0, forecast + min_stock - stock)
