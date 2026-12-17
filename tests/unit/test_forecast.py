import pytest

from core.forecast import InsufficientDataError, forecast_next_week, suggested_qty


@pytest.mark.parametrize("weekly_sales", [[10, 10, 10], []])
def test_forecast_next_week_insufficient_data(monkeypatch, weekly_sales):
    monkeypatch.delenv("FORECAST_MIN_WEEKS", raising=False)
    with pytest.raises(InsufficientDataError):
        forecast_next_week(weekly_sales)


@pytest.mark.parametrize(
    "weekly_sales, expected",
    [
        ([10, 20, 30, 40], 25),
        ([100, 10, 20, 30, 40], 25),
        ([1, 1, 1, 2], 2),
    ],
)
def test_forecast_next_week_valid(monkeypatch, weekly_sales, expected):
    monkeypatch.delenv("FORECAST_MIN_WEEKS", raising=False)
    assert forecast_next_week(weekly_sales) == expected


def test_forecast_next_week_custom_env_weeks(monkeypatch):
    monkeypatch.setenv("FORECAST_MIN_WEEKS", "2")
    assert forecast_next_week([100, 10, 21]) == 16


@pytest.mark.parametrize(
    "forecast, min_stock, stock, expected",
    [
        (25, 10, 5, 30),
        (25, 10, 35, 0),
        (25, 10, 100, 0),
    ],
)
def test_suggested_qty(forecast, min_stock, stock, expected):
    assert suggested_qty(forecast, min_stock, stock) == expected
