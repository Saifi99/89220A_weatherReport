# Weather Report

**Is the climate really changing where we live?**

This project fetches and analyses decades of historical daily weather data for a set of cities with different climates, in order to uncover long-term temperature trends, anomalies and changes in extreme events.


## Research questions

1. **Warming trend:** how much has the average temperature of each city changed since 1940, and how fast is it changing per decade?
2. **Extreme heat:** have heatwaves become more frequent and longer over time?
3. **Precipitation:** have heavy-rainfall days become more frequent?
4. **Seasons and regions:** how do the seasonal cycles differ between cities in different climate zones?

## Cities

| City | Country | Climate | Latitude | Longitude |
|---|---|---|---|---|
| Milan | Italy | Humid subtropical | 45.46 | 9.19 |
| Cairo | Egypt | Hot desert | 30.04 | 31.24 |
| Singapore | Singapore | Tropical rainforest | 1.35 | 103.82 |
| Reykjavik | Iceland | Subpolar oceanic | 64.15 | -21.94 |
| Sydney | Australia | Humid subtropical (southern hemisphere) | -33.87 | 151.21 |

The period analysed is **1940 to 2025**.

## Data source

Historical daily weather data comes from the free
[Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). The variables used are:

- daily maximum, minimum and mean temperature (`temperature_2m_max`, `temperature_2m_min`, `temperature_2m_mean`)
- daily precipitation sum (`precipitation_sum`)

The first run downloads the data and caches it locally as CSV files in `data/`, so later runs do not call the API again. The `data/` folder is not tracked by Git.

## Methodology

- **Cleaning and aggregation** (`pandas`): parse dates, handle missing values, aggregate daily data to monthly, seasonal and annual values.
- **Temperature anomalies:** difference from the 1961-1990 climatological baseline of each city.
- **Trend estimation** (`scipy`): linear regression of annual mean temperature against year, reported in °C per decade with its p-value.
- **Heatwaves:** at least 3 consecutive days with maximum temperature above the 95th percentile of the baseline period for that calendar day. Counted per year.
- **Heavy rainfall:** days with precipitation above the 95th percentile of wet days in the baseline period. Counted per year.

## Visualisations

- Temperature anomaly time series with trend line
- Heatmap of monthly average temperatures
- Warming stripes per city
- Comparison of cities
- Heatwave and heavy-rain frequency per decade

All figures are saved in `figures/`.

## Project structure

```
89220A_weatherReport/
├── src/weather/
│   ├── __init__.py
│   ├── data.py          # API access, error handling, local caching
│   ├── processing.py    # cleaning and aggregation with pandas
│   ├── analysis.py      # anomalies, trends, extreme events
│   └── plots.py         # plotting functions
├── notebooks/
│   └── analysis.ipynb   # presentation notebook (uses the package code)
├── tests/               # unit tests
├── figures/             # generated plots
├── data/                # cached data (not tracked by Git)
├── app.py               # Streamlit web app
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.10 or newer
- Libraries listed in `requirements.txt`: `requests`, `pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`, `streamlit`, `pytest`

## Setup

```bash
git clone https://github.com/Saifi99/89220A_weatherReport.git
cd 89220A_weatherReport
python -m venv .venv
```

Activate the virtual environment:

- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- macOS / Linux: `source .venv/bin/activate`

Install the dependencies:

```bash
pip install -r requirements.txt
```

## Usage

Run the notebook:

```bash
jupyter notebook notebooks/analysis.ipynb
```

Run the Streamlit app:

```bash
streamlit run app.py
```

Run the tests:

```bash
pytest
```

## Results

All figures below are produced by the code in `src/weather/` and discussed in `notebooks/analysis.ipynb`. Anomalies are measured against each city's 1961-1990 average.

### Warming trend

Every city shows a statistically significant warming trend between 1940 and 2025 (all p-values below 0.001):

| City | Trend (°C per decade) | Approx. total warming 1940-2025 | R² |
|---|---|---|---|
| Milan | +0.31 ± 0.03 | +2.6 °C | 0.54 |
| Cairo | +0.13 ± 0.03 | +1.1 °C | 0.19 |
| Sydney | +0.13 ± 0.01 | +1.1 °C | 0.46 |
| Reykjavik | +0.12 ± 0.03 | +1.0 °C | 0.14 |
| Singapore | +0.11 ± 0.01 | +0.9 °C | 0.62 |

Trends are slopes of a linear regression of annual mean temperature against year, with standard errors. Milan warms about two to three times faster than the other cities. The fit is tightest in Singapore, where year-to-year variability is small, and loosest in Reykjavik and Cairo, where it is large.

![Warming trend per city](figures/trends.png)
![Warming stripes](figures/warming_stripes.png)

### Heatwaves

A hot day is a day whose maximum temperature exceeds the 95th percentile of that calendar day in 1961-1990, and a heatwave is a run of at least 3 consecutive hot days. Average heatwave days per year:

| City | 1960s | 1980s | 2010s | 2020s* |
|---|---|---|---|---|
| Milan | 9.3 | 9.2 | 43.0 | 65.3 |
| Cairo | 9.2 | 4.7 | 17.1 | 62.5 |
| Sydney | 3.4 | 2.2 | 8.4 | 12.7 |
| Reykjavik | 10.7 | 3.6 | 17.1 | 11.5 |
| Singapore | 3.0 | 7.0 | 64.1 | 210.7 |

\*The 2020s cover only 2020-2025.

Heatwave days are several times more frequent in recent decades than in the baseline decades, in every city except Reykjavik, where the increase peaked in the 2000s and is less consistent. Because thresholds are relative to each city's own climate, absolute values cannot be compared between cities: Singapore's temperature varies so little that a small warming moves most days above the threshold.

![Heatwave days per decade](figures/heatwave_days_per_decade.png)

### Heavy rainfall

Heavy-rain days (precipitation above the 95th percentile of wet days in 1961-1990) increased in Singapore (about 14 days per year in the 1960s, 34 in the 2010s) and Reykjavik (about 10 to 13, and 23 in the 2020s). In Milan the change is small (about 6 to 7 days per year), and in Cairo heavy-rain days are almost non-existent. The signal is less consistent than for temperature.

### Seasons

The average seasonal cycle differs strongly between climates: Sydney's seasons are reversed relative to the northern hemisphere, Singapore has almost no seasonal cycle, Cairo has very hot summers, and Reykjavik stays cold throughout the year (see the climatology heatmap in the notebook).

## Limitations

- The data is a reanalysis (ERA5-based) on a grid, not station measurements. Precipitation in particular is model-derived, and the earliest years are less constrained by observations.
- Heatwave and heavy-rain thresholds are relative to each city's 1961-1990 climate.
- Only five cities were analysed, so the results do not give a global picture.
- The 2020s are an incomplete decade.
