"""Plotting functions for the weather analysis."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from weather.analysis import BASELINE
from weather.data import CITIES
from weather.processing import pivot_month_year

FIGURES_DIR = Path(__file__).resolve().parents[2] / "figures"
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def apply_style() -> None:
    """Apply the common seaborn style used by all figures."""
    sns.set_theme(style="whitegrid", context="notebook")


def _city_colors() -> dict[str, tuple[float, float, float]]:
    """Return a fixed colour for every city, so colours match across plots."""
    return dict(zip(CITIES, sns.color_palette("tab10", len(CITIES))))


def _ordered_cities(cities) -> list[str]:
    """Return the given city names in the order used in ``CITIES``."""
    present = set(cities)
    return [city for city in CITIES if city in present]


def plot_anomalies(
    annual: pd.DataFrame,
    city: str,
    window: int = 10,
    baseline: tuple[int, int] = BASELINE,
) -> Figure:
    """Plot the annual temperature anomaly of one city with its trend.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``anomaly``
            (see ``analysis.add_anomalies``).
        city: City to plot.
        window: Length in years of the rolling mean.
        baseline: Baseline period, used only for the axis label.

    Returns:
        The matplotlib figure.
    """
    data = (
        annual[annual["city"] == city]
        .dropna(subset=["anomaly"])
        .sort_values("year")
    )
    fig, ax = plt.subplots(figsize=(10, 4.5))

    colors = np.where(data["anomaly"] >= 0, "#d6604d", "#4393c3")
    ax.bar(data["year"], data["anomaly"], color=colors, width=0.8)

    rolling = data["anomaly"].rolling(window, center=True).mean()
    ax.plot(data["year"], rolling, color="black", linewidth=2,
            label=f"{window}-year rolling mean")

    slope, intercept = np.polyfit(data["year"], data["anomaly"], 1)
    ax.plot(data["year"], slope * data["year"] + intercept, "--", color="black",
            linewidth=1.5, label=f"Linear trend: {slope * 10:+.2f} °C per decade")

    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set(
        title=f"{city}: annual temperature anomaly",
        xlabel="Year",
        ylabel=f"Anomaly vs {baseline[0]}-{baseline[1]} (°C)",
    )
    ax.legend(loc="upper left")
    fig.tight_layout()
    return fig

def plot_anomaly_frame(
    annual: pd.DataFrame,
    city: str,
    up_to_year: int,
    baseline: tuple[int, int] = BASELINE,
) -> Figure:
    """Plot the annual anomaly of one city up to a given year.

    The axes always cover the full period, so successive frames can be
    shown one after the other as an animation.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``anomaly``.
        city: City to plot.
        up_to_year: Last year (inclusive) whose bar is drawn.
        baseline: Baseline period, used only for the axis label.

    Returns:
        The matplotlib figure.
    """
    full = (
        annual[annual["city"] == city]
        .dropna(subset=["anomaly"])
        .sort_values("year")
    )
    shown = full[full["year"] <= up_to_year]

    fig, ax = plt.subplots(figsize=(10, 4.5))
    colors = np.where(shown["anomaly"] >= 0, "#d6604d", "#4393c3")
    ax.bar(shown["year"], shown["anomaly"], color=colors, width=0.8)

    margin = 0.1 * (full["anomaly"].max() - full["anomaly"].min())
    ax.set_xlim(full["year"].min() - 1, full["year"].max() + 1)
    ax.set_ylim(full["anomaly"].min() - margin, full["anomaly"].max() + margin)
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.text(0.02, 0.95, str(up_to_year), transform=ax.transAxes, va="top",
            fontsize=22, fontweight="bold", color="grey")
    ax.set(
        title=f"{city}: annual temperature anomaly",
        xlabel="Year",
        ylabel=f"Anomaly vs {baseline[0]}-{baseline[1]} (°C)",
    )
    fig.tight_layout()
    return fig


def plot_warming_stripes(annual: pd.DataFrame, cities: list[str] | None = None) -> Figure:
    """Plot "warming stripes": one coloured stripe per year and city.

    Each city uses its own symmetric colour scale, so stripes show the
    pattern within a city rather than absolute differences between cities.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``anomaly``.
        cities: Cities to show. Defaults to all cities in ``annual``.

    Returns:
        The matplotlib figure.
    """
    names = _ordered_cities(annual["city"].unique() if cities is None else cities)
    fig, axes = plt.subplots(
        len(names), 1, figsize=(10, 1.1 * len(names) + 0.9),
        sharex=True, squeeze=False,
    )
    for ax, city in zip(axes[:, 0], names):
        data = annual[annual["city"] == city].dropna(subset=["anomaly"]).sort_values("year")
        limit = data["anomaly"].abs().max()
        ax.imshow(
            data["anomaly"].to_numpy()[np.newaxis, :],
            aspect="auto", cmap="RdBu_r", vmin=-limit, vmax=limit,
            extent=(data["year"].min() - 0.5, data["year"].max() + 0.5, 0, 1),
        )
        ax.set_yticks([])
        ax.grid(False)
        ax.set_ylabel(city, rotation=0, ha="right", va="center")

    axes[-1, 0].set_xlabel("Year")
    fig.suptitle("Warming stripes (blue: cooler, red: warmer than the baseline)")
    fig.tight_layout()
    return fig


def plot_monthly_heatmap(monthly: pd.DataFrame, city: str) -> Figure:
    """Plot a heatmap of monthly mean temperatures (months by years).

    Args:
        monthly: Monthly data (see ``processing.to_monthly``).
        city: City to plot.

    Returns:
        The matplotlib figure.
    """
    table = pivot_month_year(monthly, city)
    fig, ax = plt.subplots(figsize=(12, 4.5))
    sns.heatmap(table, cmap="coolwarm", ax=ax,
                cbar_kws={"label": "Mean temperature (°C)"})

    ax.set_yticks(np.arange(12) + 0.5)
    ax.set_yticklabels(MONTH_LABELS, rotation=0)
    years = list(table.columns)
    positions = [i for i, year in enumerate(years) if year % 10 == 0]
    ax.set_xticks([i + 0.5 for i in positions])
    ax.set_xticklabels([years[i] for i in positions], rotation=0)
    ax.set(title=f"{city}: monthly mean temperature", xlabel="Year", ylabel="")
    fig.tight_layout()
    return fig


def plot_climatology_heatmap(
    monthly: pd.DataFrame, baseline: tuple[int, int] = BASELINE
) -> Figure:
    """Compare the average seasonal cycle of all cities in one heatmap.

    Args:
        monthly: Monthly data (see ``processing.to_monthly``).
        baseline: Years used to compute the monthly averages.

    Returns:
        The matplotlib figure.
    """
    base = monthly[monthly["year"].between(*baseline)]
    table = base.pivot_table(index="city", columns="month", values="temp_mean", aggfunc="mean")
    table = table.reindex(_ordered_cities(table.index))
    table.columns = MONTH_LABELS

    fig, ax = plt.subplots(figsize=(10, 3.8))
    sns.heatmap(table, annot=True, fmt=".0f", cmap="coolwarm", ax=ax,
                cbar_kws={"label": "Mean temperature (°C)"})
    ax.set(title=f"Average monthly temperature, {baseline[0]}-{baseline[1]}",
           xlabel="", ylabel="")
    ax.tick_params(axis="y", rotation=0)
    fig.tight_layout()
    return fig


def plot_city_comparison(annual: pd.DataFrame, window: int = 10) -> Figure:
    """Compare the rolling-mean temperature anomaly of all cities.

    Args:
        annual: Annual data with columns ``city``, ``year`` and ``anomaly``.
        window: Length in years of the rolling mean.

    Returns:
        The matplotlib figure.
    """
    colors = _city_colors()
    fig, ax = plt.subplots(figsize=(10, 5))
    for city in _ordered_cities(annual["city"].unique()):
        data = annual[annual["city"] == city].sort_values("year")
        rolling = data["anomaly"].rolling(window, center=True).mean()
        ax.plot(data["year"], rolling, label=city, color=colors[city], linewidth=2)

    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set(title=f"Temperature anomaly by city ({window}-year rolling mean)",
           xlabel="Year", ylabel="Anomaly (°C)")
    ax.legend(title="City")
    fig.tight_layout()
    return fig


def plot_trends(trends: pd.DataFrame) -> Figure:
    """Plot the warming trend of each city with a 95% confidence interval.

    Args:
        trends: Output of ``analysis.warming_trend``.

    Returns:
        The matplotlib figure.
    """
    colors = _city_colors()
    ordered = trends.sort_values("slope_per_decade", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(
        ordered["city"], ordered["slope_per_decade"],
        yerr=1.96 * ordered["std_err_per_decade"], capsize=5,
        color=[colors[city] for city in ordered["city"]],
    )
    ax.set(title="Warming trend per decade (with 95% confidence interval)",
           xlabel="", ylabel="Trend (°C per decade)")
    fig.tight_layout()
    return fig


def plot_decade_bars(decade_df: pd.DataFrame, column: str, ylabel: str, title: str) -> Figure:
    """Plot a yearly average per decade, one panel per city.

    Each panel has its own y-axis, because cities differ a lot in scale.

    Args:
        decade_df: Output of ``analysis.per_decade``.
        column: Column to plot.
        ylabel: Label of the y-axis.
        title: Title of the whole figure.

    Returns:
        The matplotlib figure.
    """
    colors = _city_colors()
    names = _ordered_cities(decade_df["city"].unique())
    ncols = min(3, len(names))
    nrows = math.ceil(len(names) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.2 * ncols, 3.2 * nrows),
                             squeeze=False)

    for ax, city in zip(axes.ravel(), names):
        data = decade_df[decade_df["city"] == city].sort_values("decade")
        ax.bar(data["decade"].astype(str) + "s", data[column], color=colors[city])
        ax.set_title(city)
        ax.tick_params(axis="x", rotation=60)
    for ax in axes.ravel()[len(names):]:
        ax.set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel(ylabel)

    fig.suptitle(title)
    fig.tight_layout()
    return fig


def save_figure(fig: Figure, name: str, directory: Path = FIGURES_DIR) -> Path:
    """Save a figure as a PNG file.

    Args:
        fig: Figure to save.
        name: File name without extension.
        directory: Output folder, created if it does not exist.

    Returns:
        Path of the saved file.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    return path