"""Clean and aggregate daily weather data with pandas."""

from __future__ import annotations

import pandas as pd

from weather.data import CITIES

TEMP_COLUMNS = ["temp_max", "temp_min", "temp_mean"]
PLAUSIBLE_TEMP_RANGE = (-90.0, 60.0)  # degrees Celsius
MAX_INTERPOLATION_GAP = 3  # days
MIN_DAYS_PER_YEAR = 350
MIN_DAYS_PER_SEASON = 80

# Meteorological seasons for the northern hemisphere.
_SEASON_BY_MONTH = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Spring", 4: "Spring", 5: "Spring",
    6: "Summer", 7: "Summer", 8: "Summer",
    9: "Autumn", 10: "Autumn", 11: "Autumn",
}


def clean_daily(df: pd.DataFrame, max_gap: int = MAX_INTERPOLATION_GAP) -> pd.DataFrame:
    """Clean raw daily data.

    Removes duplicate city-day rows, sorts by city and date, sets physically
    implausible temperatures to missing, and linearly interpolates short gaps
    in the temperature columns. Precipitation gaps are left missing.

    Args:
        df: Raw daily data with columns ``city``, ``date`` and the weather
            variables.
        max_gap: Maximum number of consecutive missing days to interpolate.

    Returns:
        Cleaned DataFrame with the same columns.
    """
    out = (
        df.drop_duplicates(subset=["city", "date"])
        .sort_values(["city", "date"])
        .reset_index(drop=True)
    )
    low, high = PLAUSIBLE_TEMP_RANGE
    for col in TEMP_COLUMNS:
        out[col] = out[col].where(out[col].between(low, high))
        out[col] = out.groupby("city")[col].transform(
            lambda s: s.interpolate(limit=max_gap, limit_area="inside")
        )
    return out


def missing_report(df: pd.DataFrame) -> pd.DataFrame:
    """Count missing values per city and variable.

    Args:
        df: Daily data with a ``city`` column.

    Returns:
        DataFrame indexed by city with one column per weather variable,
        containing the number of missing days.
    """
    variables = [c for c in df.columns if c not in ("city", "date")]
    return df.groupby("city")[variables].apply(lambda g: g.isna().sum())


def add_calendar_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add year, month and season columns to daily data.

    Seasons are meteorological and hemisphere-aware: for cities south of the
    equator the seasons are shifted by six months. ``season_year`` assigns
    December to the following year, so that a winter (December-February)
    belongs to a single year.

    Args:
        df: Daily data with ``city`` and ``date`` columns.

    Returns:
        Copy of ``df`` with extra columns ``year``, ``month``, ``season``
        and ``season_year``.
    """
    out = df.copy()
    out["year"] = out["date"].dt.year
    out["month"] = out["date"].dt.month

    southern = out["city"].map(lambda city: CITIES[city]["latitude"] < 0)
    season_month = out["month"].where(~southern, (out["month"] + 5) % 12 + 1)
    out["season"] = season_month.map(_SEASON_BY_MONTH)
    out["season_year"] = out["year"] + (out["month"] == 12).astype(int)
    return out


def to_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily data to monthly values.

    Args:
        df: Cleaned daily data.

    Returns:
        DataFrame with one row per city, year and month: mean of the daily
        temperatures and total precipitation (mm).
    """
    daily = add_calendar_columns(df)
    return daily.groupby(["city", "year", "month"], as_index=False).agg(
        temp_mean=("temp_mean", "mean"),
        temp_max=("temp_max", "mean"),
        temp_min=("temp_min", "mean"),
        precip=("precip", lambda s: s.sum(min_count=1)),
    )


def to_annual(df: pd.DataFrame, min_days: int = MIN_DAYS_PER_YEAR) -> pd.DataFrame:
    """Aggregate daily data to annual values, keeping only complete years.

    Args:
        df: Cleaned daily data.
        min_days: Minimum number of days with a temperature to keep a year.

    Returns:
        DataFrame with one row per city and year: mean of the daily
        temperatures, total precipitation (mm) and ``n_days``.
    """
    daily = add_calendar_columns(df)
    annual = daily.groupby(["city", "year"], as_index=False).agg(
        temp_mean=("temp_mean", "mean"),
        temp_max=("temp_max", "mean"),
        temp_min=("temp_min", "mean"),
        precip=("precip", lambda s: s.sum(min_count=1)),
        n_days=("temp_mean", "count"),
    )
    return annual[annual["n_days"] >= min_days].reset_index(drop=True)


def to_seasonal(df: pd.DataFrame, min_days: int = MIN_DAYS_PER_SEASON) -> pd.DataFrame:
    """Aggregate daily data to seasonal values, keeping only complete seasons.

    Args:
        df: Cleaned daily data.
        min_days: Minimum number of days with a temperature to keep a season.

    Returns:
        DataFrame with one row per city, season year and season.
    """
    daily = add_calendar_columns(df)
    seasonal = daily.groupby(["city", "season_year", "season"], as_index=False).agg(
        temp_mean=("temp_mean", "mean"),
        precip=("precip", lambda s: s.sum(min_count=1)),
        n_days=("temp_mean", "count"),
    )
    return seasonal[seasonal["n_days"] >= min_days].reset_index(drop=True)


def pivot_month_year(
    monthly: pd.DataFrame, city: str, value: str = "temp_mean"
) -> pd.DataFrame:
    """Reshape monthly data into a month-by-year table for heatmaps.

    Args:
        monthly: Output of ``to_monthly``.
        city: City to select.
        value: Column to place in the table cells.

    Returns:
        DataFrame with months (1-12) as rows and years as columns.
    """
    subset = monthly[monthly["city"] == city]
    return subset.pivot(index="month", columns="year", values=value)