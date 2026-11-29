"""Unit tests for the analysis module."""

import numpy as np
import pandas as pd
import pytest

from weather.analysis import add_anomalies, heatwave_summary, warming_trend


def make_annual() -> pd.DataFrame:
    """Annual data warming by exactly 0.03 °C per year."""
    years = np.arange(1961, 2021)
    return pd.DataFrame(
        {"city": "Milan", "year": years, "temp_mean": 10 + 0.03 * (years - 1961)}
    )


def test_warming_trend_recovers_known_slope():
    trend = warming_trend(make_annual())
    assert trend.loc[0, "slope_per_decade"] == pytest.approx(0.3)


def test_anomalies_average_zero_over_baseline():
    out = add_anomalies(make_annual())
    baseline = out[out["year"].between(1961, 1990)]
    assert baseline["anomaly"].mean() == pytest.approx(0, abs=1e-9)


def test_heatwave_counts():
    dates = pd.date_range("1961-01-01", "2000-12-31", freq="D")
    daily = pd.DataFrame({"city": "Milan", "date": dates, "temp_max": 20.0})
    wave = daily["date"].between("2000-07-10", "2000-07-13")  # 4 hot days in a row
    single = daily["date"] == "2000-08-01"  # 1 isolated hot day
    daily.loc[wave | single, "temp_max"] = 30.0

    result = heatwave_summary(daily)
    row = result[result["year"] == 2000].iloc[0]
    assert row["hot_days"] == 5
    assert row["heatwave_days"] == 4
    assert row["heatwave_events"] == 1