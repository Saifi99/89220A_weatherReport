"""Fetch and cache historical daily weather data from the Open-Meteo API."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

API_URL = "https://archive-api.open-meteo.com/v1/archive"
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

DEFAULT_START = "1940-01-01"
DEFAULT_END = "2025-12-31"

CITIES = {
    "Milan": {"latitude": 45.46, "longitude": 9.19},
    "Cairo": {"latitude": 30.04, "longitude": 31.24},
    "Singapore": {"latitude": 1.35, "longitude": 103.82},
    "Reykjavik": {"latitude": 64.15, "longitude": -21.94},
    "Sydney": {"latitude": -33.87, "longitude": 151.21},
}

# API variable name -> column name used in the project
DAILY_VARIABLES = {
    "temperature_2m_max": "temp_max",
    "temperature_2m_min": "temp_min",
    "temperature_2m_mean": "temp_mean",
    "precipitation_sum": "precip",
}

EXPECTED_COLUMNS = ["city", "date", *DAILY_VARIABLES.values()]


class DataFetchError(Exception):
    """Raised when weather data cannot be downloaded or parsed."""


def _get_coordinates(city: str) -> dict[str, float]:
    """Return the coordinates of a known city.

    Args:
        city: City name, as a key of ``CITIES``.

    Returns:
        Dictionary with ``latitude`` and ``longitude``.

    Raises:
        ValueError: If the city is not in ``CITIES``.
    """
    try:
        return CITIES[city]
    except KeyError:
        known = ", ".join(CITIES)
        raise ValueError(f"Unknown city '{city}'. Known cities: {known}") from None


def _parse_response(payload: dict, city: str) -> pd.DataFrame:
    """Convert an Open-Meteo JSON payload into a DataFrame.

    Args:
        payload: Decoded JSON response from the API.
        city: City name, stored in a ``city`` column.

    Returns:
        DataFrame with columns ``city``, ``date`` and the daily variables.

    Raises:
        DataFetchError: If the payload does not contain daily data.
    """
    daily = payload.get("daily")
    if not daily or "time" not in daily:
        raise DataFetchError(f"Unexpected API response for {city}: no daily data")

    df = (
        pd.DataFrame(daily)
        .rename(columns={"time": "date", **DAILY_VARIABLES})
        .assign(date=lambda frame: pd.to_datetime(frame["date"]), city=city)
    )
    return df[EXPECTED_COLUMNS]


def fetch_city(
    city: str,
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    timeout: float = 60.0,
    max_retries: int = 5,
    backoff: float = 15.0,
) -> pd.DataFrame:
    """Download daily weather data for one city from Open-Meteo.

    Connection errors, timeouts, rate limiting (HTTP 429) and server errors
    (HTTP 5xx) are retried with exponential backoff.

    Args:
        city: City name, a key of ``CITIES``.
        start: First day to download, formatted ``YYYY-MM-DD``.
        end: Last day to download, formatted ``YYYY-MM-DD``.
        timeout: Seconds to wait for each request.
        max_retries: Maximum number of attempts.
        backoff: Seconds to wait after the first failed attempt; doubles
            after every further failure.

    Returns:
        DataFrame with columns ``city``, ``date``, ``temp_max``,
        ``temp_min``, ``temp_mean`` and ``precip``.

    Raises:
        ValueError: If the city is unknown.
        DataFetchError: If the data cannot be retrieved after all attempts.
    """
    coordinates = _get_coordinates(city)
    params = {
        **coordinates,
        "start_date": start,
        "end_date": end,
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": "auto",
    }

    last_error = "unknown error"
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(API_URL, params=params, timeout=timeout)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = str(exc)
        else:
            if response.status_code == 200:
                try:
                    return _parse_response(response.json(), city)
                except ValueError as exc:
                    raise DataFetchError(f"Invalid JSON for {city}: {exc}") from exc
            if response.status_code == 429 or response.status_code >= 500:
                last_error = f"HTTP {response.status_code}: {response.text[:150]}"
            else:
                # Client error (e.g. bad dates): retrying will not help.
                raise DataFetchError(
                    f"API rejected the request for {city} "
                    f"(HTTP {response.status_code}): {response.text[:200]}"
                )

        if attempt < max_retries:
            wait = backoff * 2 ** (attempt - 1)
            logger.warning(
                "Attempt %d/%d for %s failed (%s). Retrying in %.0f s",
                attempt,
                max_retries,
                city,
                last_error,
                wait,
            )
            time.sleep(wait)

    raise DataFetchError(f"Could not fetch {city} after {max_retries} attempts: {last_error}")


def _cache_path(city: str, data_dir: Path) -> Path:
    """Return the CSV path used to cache a city's data."""
    return Path(data_dir) / f"{city.lower()}.csv"


def _read_cache(path: Path, start: str, end: str) -> pd.DataFrame | None:
    """Read a cached CSV if it is valid and covers the requested period.

    Args:
        path: Location of the cached CSV file.
        start: First required day, formatted ``YYYY-MM-DD``.
        end: Last required day, formatted ``YYYY-MM-DD``.

    Returns:
        The cached data restricted to ``start``-``end``, or ``None`` if the
        file is missing, unreadable, malformed or does not cover the period.
    """
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, parse_dates=["date"])
    except (OSError, ValueError, pd.errors.ParserError) as exc:
        logger.warning("Ignoring unreadable cache %s: %s", path, exc)
        return None

    if list(df.columns) != EXPECTED_COLUMNS or df.empty:
        logger.warning("Ignoring cache %s: unexpected columns or empty file", path)
        return None
    if df["date"].min() > pd.Timestamp(start) or df["date"].max() < pd.Timestamp(end):
        logger.info("Cache %s does not cover %s to %s", path, start, end)
        return None

    in_range = df["date"].between(pd.Timestamp(start), pd.Timestamp(end))
    return df.loc[in_range].reset_index(drop=True)


def load_city(
    city: str,
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    data_dir: Path = DATA_DIR,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Load daily weather data for one city, using a local CSV cache.

    The data is downloaded only if no valid cache exists (or if
    ``force_refresh`` is set) and is then saved to ``<data_dir>/<city>.csv``.

    Args:
        city: City name, a key of ``CITIES``.
        start: First day, formatted ``YYYY-MM-DD``.
        end: Last day, formatted ``YYYY-MM-DD``.
        data_dir: Folder where cached CSV files are stored.
        force_refresh: If True, ignore the cache and download again.

    Returns:
        DataFrame with columns ``city``, ``date``, ``temp_max``,
        ``temp_min``, ``temp_mean`` and ``precip``.

    Raises:
        ValueError: If the city is unknown.
        DataFetchError: If a download is needed and fails.
    """
    path = _cache_path(city, data_dir)
    if not force_refresh:
        cached = _read_cache(path, start, end)
        if cached is not None:
            logger.info("Loaded %s from cache", city)
            return cached

    logger.info("Downloading %s from Open-Meteo", city)
    df = fetch_city(city, start, end)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def load_all_cities(
    cities: list[str] | None = None,
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    data_dir: Path = DATA_DIR,
    force_refresh: bool = False,
    pause: float = 1.0,
) -> pd.DataFrame:
    """Load daily weather data for several cities into one DataFrame.

    Args:
        cities: City names to load. Defaults to all keys of ``CITIES``.
        start: First day, formatted ``YYYY-MM-DD``.
        end: Last day, formatted ``YYYY-MM-DD``.
        data_dir: Folder where cached CSV files are stored.
        force_refresh: If True, ignore the cache and download again.
        pause: Seconds to wait between downloads, to respect API rate limits.

    Returns:
        Concatenated DataFrame with one row per city and day.

    Raises:
        ValueError: If a city is unknown.
        DataFetchError: If a download is needed and fails.
    """
    names = list(CITIES) if cities is None else cities
    frames = []
    for i, name in enumerate(names):
        needs_download = force_refresh or _read_cache(_cache_path(name, data_dir), start, end) is None
        if needs_download and i > 0:
            time.sleep(pause)
        frames.append(load_city(name, start, end, data_dir, force_refresh))
    return pd.concat(frames, ignore_index=True)
