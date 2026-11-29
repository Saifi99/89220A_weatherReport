"""Streamlit web app for exploring the climate of five cities.

Run from the repository root with:

    streamlit run app.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import time

from weather import plots
from weather.analysis import (
    add_anomalies,
    heatwave_summary,
    heavy_rain_summary,
    per_decade,
    warming_trend,
)
from weather.data import CITIES, DataFetchError, load_all_cities
from weather.processing import clean_daily, to_annual, to_monthly

MIN_YEARS = 10
SPEED_STEPS = {"Slow": 1, "Normal": 2, "Fast": 4}  # years per frame


@st.cache_data(show_spinner="Loading and processing data...")
def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load the weather data and compute all yearly and monthly tables.

    The result is cached by Streamlit, so the work is done only once.

    Returns:
        Tuple ``(annual, monthly, heatwaves, heavy_rain)`` of DataFrames.
        ``annual`` includes the temperature anomalies.
    """
    daily = clean_daily(load_all_cities())
    annual = add_anomalies(to_annual(daily))
    monthly = to_monthly(daily)
    return annual, monthly, heatwave_summary(daily), heavy_rain_summary(daily)


def show_figure(fig: plt.Figure) -> None:
    """Display a matplotlib figure in the app and free its memory.

    Args:
        fig: Figure to display.
    """
    st.pyplot(fig)
    plt.close(fig)


def filter_years(df: pd.DataFrame, first: int, last: int) -> pd.DataFrame:
    """Keep only the rows of a yearly table within a range of years.

    Args:
        df: DataFrame with a ``year`` column.
        first: First year to keep (inclusive).
        last: Last year to keep (inclusive).

    Returns:
        The filtered DataFrame.
    """
    return df[df["year"].between(first, last)]

def play_anomaly_animation(annual: pd.DataFrame, city: str, step: int) -> None:
    """Animate the annual anomaly of a city, one frame per ``step`` years.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``anomaly``.
        city: City to animate.
        step: Number of years added between two frames.
    """
    data = annual[annual["city"] == city]
    first, last = int(data["year"].min()), int(data["year"].max())
    years = sorted(set(range(first, last + 1, step)) | {last})

    placeholder = st.empty()
    for year in years:
        fig = plots.plot_anomaly_frame(annual, city, year)
        placeholder.pyplot(fig)
        plt.close(fig)
        time.sleep(0.05)

def main() -> None:
    """Build the page: sidebar controls, summary metrics and tabs of plots."""
    st.set_page_config(page_title="Weather Report", layout="wide")
    plots.apply_style()

    st.title("Is the climate really changing where we live?")
    st.caption(
        "Historical daily weather (1940-2025) from the Open-Meteo API. "
        "Anomalies are relative to each city's 1961-1990 average."
    )

    try:
        annual, monthly, heatwaves, heavy_rain = load_data()
    except DataFetchError as error:
        st.error(f"Could not load the weather data: {error}")
        st.stop()

    st.sidebar.header("Controls")
    city = st.sidebar.selectbox("City", list(CITIES))
    year_min, year_max = int(annual["year"].min()), int(annual["year"].max())
    first, last = st.sidebar.slider(
        "Years", year_min, year_max, (year_min, year_max)
    )
    if last - first + 1 < MIN_YEARS:
        st.warning(f"Please select at least {MIN_YEARS} years.")
        st.stop()

    annual_f = filter_years(annual, first, last)
    monthly_f = filter_years(monthly, first, last)
    heatwaves_f = filter_years(heatwaves, first, last)
    rain_f = filter_years(heavy_rain, first, last)

    trend = warming_trend(annual_f[annual_f["city"] == city]).iloc[0]
    col1, col2, col3 = st.columns(3)
    col1.metric("Warming trend", f"{trend['slope_per_decade']:+.2f} °C / decade")
    col2.metric("R²", f"{trend['r_squared']:.2f}")
    col3.metric("p-value", f"{trend['p_value']:.1e}")

    tab_temp, tab_extremes, tab_seasons, tab_compare, tab_anim = st.tabs(
        ["Temperature", "Heatwaves and rain", "Seasons", "Compare cities", "Animation"]
    )
    
    

    with tab_temp:
        show_figure(plots.plot_anomalies(annual_f, city))
        show_figure(plots.plot_warming_stripes(annual_f, [city]))

    with tab_extremes:
        left, right = st.columns(2)
        with left:
            decades = per_decade(
                heatwaves_f[heatwaves_f["city"] == city], "heatwave_days"
            )
            show_figure(
                plots.plot_decade_bars(
                    decades, "heatwave_days", "Days per year", f"{city}: heatwave days"
                )
            )
        with right:
            decades = per_decade(rain_f[rain_f["city"] == city], "heavy_rain_days")
            show_figure(
                plots.plot_decade_bars(
                    decades, "heavy_rain_days", "Days per year", f"{city}: heavy-rain days"
                )
            )
        st.caption(
            "A hot day exceeds the 95th percentile of its calendar day in 1961-1990; "
            "a heatwave is at least 3 consecutive hot days. A heavy-rain day exceeds "
            "the 95th percentile of wet-day rainfall in 1961-1990."
        )

    with tab_seasons:
        show_figure(plots.plot_monthly_heatmap(monthly_f, city))
        show_figure(plots.plot_climatology_heatmap(monthly))

    with tab_compare:
        show_figure(plots.plot_city_comparison(annual_f))
        trends = warming_trend(annual_f)
        show_figure(plots.plot_trends(trends))
        st.dataframe(trends.set_index("city").round(3))
     
    with tab_anim:
        st.write("Watch the temperature anomaly build up, year by year.")
        speed = st.select_slider("Speed", list(SPEED_STEPS), value="Normal")
        if st.button("Play animation"):
            play_anomaly_animation(annual_f, city, SPEED_STEPS[speed])    
        


if __name__ == "__main__":
    main()