"""Compute anomalies, trends and extreme-event statistics."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

BASELINE = (1961, 1990)
HEATWAVE_PERCENTILE = 95
HEATWAVE_MIN_DAYS = 3
HEATWAVE_WINDOW = 15  # days; must be odd
HEAVY_RAIN_PERCENTILE = 95
WET_DAY_MM = 1.0


def add_anomalies(
    df: pd.DataFrame,
    value: str = "temp_mean",
    baseline: tuple[int, int] = BASELINE,
) -> pd.DataFrame:
    """Add the anomaly of a variable with respect to a baseline period.

    The anomaly is the difference between each value and the mean of the
    same city over the baseline years.

    Args:
        df: Annual or monthly data with columns ``city``, ``year`` and
            ``value``.
        value: Name of the column to compute anomalies for.
        baseline: First and last year of the baseline period (inclusive).

    Returns:
        Copy of ``df`` with an extra ``anomaly`` column.
    """
    out = df.copy()
    in_baseline = out["year"].between(*baseline)
    baseline_mean = out[in_baseline].groupby("city")[value].mean()
    out["anomaly"] = out[value] - out["city"].map(baseline_mean)
    return out


def warming_trend(annual: pd.DataFrame, value: str = "temp_mean") -> pd.DataFrame:
    """Estimate the linear trend of a variable for each city.

    Fits an ordinary least squares line of ``value`` against the year.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``value``.
        value: Name of the column to fit.

    Returns:
        DataFrame with one row per city: ``slope_per_decade`` (units of
        ``value`` per decade), ``std_err_per_decade``, ``r_squared`` and
        ``p_value``.
    """
    rows = []
    for city, group in annual.groupby("city"):
        group = group.dropna(subset=[value])
        fit = stats.linregress(group["year"], group[value])
        rows.append(
            {
                "city": city,
                "slope_per_decade": fit.slope * 10,
                "std_err_per_decade": fit.stderr * 10,
                "r_squared": fit.rvalue**2,
                "p_value": fit.pvalue,
            }
        )
    return pd.DataFrame(rows)


def daily_thresholds(
    city_df: pd.DataFrame,
    column: str = "temp_max",
    baseline: tuple[int, int] = BASELINE,
    percentile: float = HEATWAVE_PERCENTILE,
    window: int = HEATWAVE_WINDOW,
) -> pd.Series:
    """Compute a percentile threshold for every calendar day.

    For each day of the year, the percentile is taken over all baseline
    years and over a window of days centred on that day (wrapping around
    the end of the year). The window smooths the thresholds.

    Args:
        city_df: Daily data of a single city with a ``date`` column.
        column: Variable to compute thresholds for.
        baseline: First and last year of the baseline period (inclusive).
        percentile: Percentile to compute (0-100).
        window: Window length in days (odd).

    Returns:
        Series indexed by ``"MM-DD"`` strings (366 entries, in calendar
        order) containing the thresholds.
    """
    base = city_df[city_df["date"].dt.year.between(*baseline)]
    table = base.assign(
        key=base["date"].dt.strftime("%m-%d"), year=base["date"].dt.year
    ).pivot(index="key", columns="year", values=column)

    values = table.to_numpy()
    half = window // 2
    padded = np.vstack([values[-half:], values, values[:half]])
    thresholds = [
        np.nanpercentile(padded[i : i + window], percentile)
        for i in range(len(values))
    ]
    return pd.Series(thresholds, index=table.index, name="threshold")


def heatwave_summary(
    daily: pd.DataFrame,
    column: str = "temp_max",
    baseline: tuple[int, int] = BASELINE,
    percentile: float = HEATWAVE_PERCENTILE,
    min_days: int = HEATWAVE_MIN_DAYS,
) -> pd.DataFrame:
    """Count hot days and heatwaves per city and year.

    A day is hot if ``column`` exceeds the percentile threshold of its
    calendar day in the baseline period. A heatwave is a run of at least
    ``min_days`` consecutive hot days.

    Args:
        daily: Cleaned daily data sorted by city and date.
        column: Variable defining a hot day.
        baseline: First and last year of the baseline period (inclusive).
        percentile: Percentile used for the thresholds (0-100).
        min_days: Minimum number of consecutive hot days in a heatwave.

    Returns:
        DataFrame with one row per city and year: ``hot_days``,
        ``heatwave_days`` (days belonging to a heatwave) and
        ``heatwave_events`` (number of heatwaves starting that year).
    """
    results = []
    for city, group in daily.groupby("city"):
        group = group.sort_values("date").reset_index(drop=True)
        thresholds = daily_thresholds(group, column, baseline, percentile)
        limit = group["date"].dt.strftime("%m-%d").map(thresholds)

        hot = group[column] > limit
        run_id = (hot != hot.shift()).cumsum()
        run_length = hot.groupby(run_id).transform("size")
        in_heatwave = hot & (run_length >= min_days)
        starts = in_heatwave & (run_id != run_id.shift())

        yearly = pd.DataFrame(
            {
                "hot_days": hot.groupby(group["date"].dt.year).sum(),
                "heatwave_days": in_heatwave.groupby(group["date"].dt.year).sum(),
                "heatwave_events": starts.groupby(group["date"].dt.year).sum(),
            }
        )
        yearly.index.name = "year"
        yearly.insert(0, "city", city)
        results.append(yearly.reset_index())
    return pd.concat(results, ignore_index=True)


def heavy_rain_summary(
    daily: pd.DataFrame,
    baseline: tuple[int, int] = BASELINE,
    percentile: float = HEAVY_RAIN_PERCENTILE,
    wet_day_mm: float = WET_DAY_MM,
) -> pd.DataFrame:
    """Count heavy-rainfall days per city and year.

    The threshold of each city is the given percentile of precipitation on
    wet days (at least ``wet_day_mm``) in the baseline period. A heavy-rain
    day has precipitation above that threshold.

    Args:
        daily: Cleaned daily data.
        baseline: First and last year of the baseline period (inclusive).
        percentile: Percentile of wet-day precipitation (0-100).
        wet_day_mm: Minimum precipitation (mm) for a day to count as wet.

    Returns:
        DataFrame with one row per city and year: ``heavy_rain_days`` and
        the city's ``threshold_mm``.
    """
    results = []
    for city, group in daily.groupby("city"):
        in_baseline = group["date"].dt.year.between(*baseline)
        wet = group.loc[in_baseline & (group["precip"] >= wet_day_mm), "precip"]
        threshold = np.percentile(wet, percentile)

        heavy = group["precip"] > threshold
        counts = heavy.groupby(group["date"].dt.year).sum()
        yearly = counts.rename("heavy_rain_days").rename_axis("year").reset_index()
        yearly.insert(0, "city", city)
        yearly["threshold_mm"] = threshold
        results.append(yearly)
    return pd.concat(results, ignore_index=True)


def per_decade(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Average a yearly variable over decades.

    The last decade may be incomplete (for example 2020-2025).

    Args:
        df: Yearly data with columns ``city``, ``year`` and ``column``.
        column: Name of the column to average.

    Returns:
        DataFrame with one row per city and decade (``decade`` is the first
        year of the decade) and the mean of ``column``.
    """
    out = df.assign(decade=df["year"] // 10 * 10)
    return out.groupby(["city", "decade"], as_index=False)[column].mean()