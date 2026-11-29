"""Unit tests for the processing module."""

import pandas as pd

from weather.processing import add_calendar_columns


def test_seasons_are_hemisphere_aware():
    df = pd.DataFrame(
        {"city": ["Milan", "Sydney"], "date": pd.to_datetime(["2020-01-15"] * 2)}
    )
    out = add_calendar_columns(df)
    assert out["season"].tolist() == ["Winter", "Summer"]