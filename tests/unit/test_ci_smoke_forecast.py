"""Unit test bổ sung nhánh FORECAST_MIN_WEEKS < 1 (dùng kiểm chứng CI GitHub Actions)."""

import pytest

from core.forecast import forecast_next_week


@pytest.mark.parametrize("bad_min_weeks", ["0", "-1"])
def test_forecast_next_week_rejects_invalid_min_weeks(monkeypatch, bad_min_weeks):
    monkeypatch.setenv("FORECAST_MIN_WEEKS", bad_min_weeks)
    with pytest.raises(ValueError, match="FORECAST_MIN_WEEKS must be >= 1"):
        forecast_next_week([10, 20, 30, 40])
