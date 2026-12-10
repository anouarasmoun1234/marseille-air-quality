# Mistral and Air Quality in Marseille

## 1. Project description

This exploratory data analysis project studies the relationship between wind conditions and air pollution (NO₂ and PM10) in Marseille during 2025.

It combines hourly air pollution measurements and meteorological observations to analyse pollution concentrations, wind direction, wind speed and seasonal variations.

## 2. Data sources

| Source | Data |
|---|---|
| AtmoSud API | Hourly NO₂ and PM10 concentrations |
| Météo-France / data.gouv.fr | Wind speed, wind direction, temperature and precipitation |
| AtmoSud incident history | Documented pollution events collected through web scraping |

The study covers five air quality stations in Marseille. Marignane is used as the main meteorological station.

## 3. Project structure

```text
Projet_fouille_D_code/
├── config.toml
├── pyproject.toml
├── uv.lock
├── README.md
├── requirements.txt
├── PROJET_EDA.ipynb
├── src/
│   ├── config.py
│   ├── collecte.py
│   ├── preparation.py
│   ├── analyse.py
│   └── visualisation.py
├── tests/
│   └── test_preparation.py
├── data/
└── resultats/
```

- `config.toml`: project settings, paths, API URLs, dates and thresholds.
- `pyproject.toml`: project and development dependencies.
- `uv.lock`: locked dependency versions.
- `src/collecte.py`: data collection and web scraping.
- `src/preparation.py`: data cleaning and integration.
- `src/analyse.py`: statistical analysis and indicators.
- `src/visualisation.py`: figures and charts.
- `tests/`: automated tests.
- `PROJET_EDA.ipynb`: exploratory analysis, visualisation and interpretation.

## 4. Installation

Python 3.12 or later is required.

### Using uv

From the project directory:

```bash
uv sync
```

### Using Conda

```bash
conda create -n mistral-eda python=3.12
conda activate mistral-eda
python -m pip install -r requirements.txt ipython pytest ruff
```

## 5. Configuration

All main project settings are defined in `config.toml`:

- Data and output directories.
- API and website URLs.
- Study period.
- Air quality and meteorological stations.
- Wind speed thresholds.

The configuration is loaded using the `load_config()` function in `src/config.py`.

The data directory can also be overridden using the `DATA_DIR` environment variable.

## 6. Running the project

Open `PROJET_EDA.ipynb` in VS Code.

Select the project's Python environment as the notebook kernel and run the cells in order.

The notebook imports functions from `src/` instead of redefining them.

The collection steps may require an Internet connection to retrieve the source data.

Generated tables are stored in `resultats/tableaux/`, and figures are stored in `resultats/figures/`.

## 7. Output data

The integrated hourly dataset is saved in:

`data/intermediaires/pollution_meteo_integree_2025.csv`

Each row represents one air quality station and one UTC hour.

| Column | Description | Unit |
|---|---|---|
| `id_station` | Air quality station identifier | — |
| `date_heure_utc` | Observation timestamp in UTC | Datetime |
| `no2_ug_m3` | Nitrogen dioxide concentration | µg/m³ |
| `pm10_ug_m3` | PM10 concentration | µg/m³ |
| `vitesse_vent_ms` | Wind speed | m/s |
| `direction_vent_deg` | Wind direction | Degrees |
| `temperature_c` | Air temperature | °C |
| `precipitation_mm` | Precipitation | mm |
| `appariement_meteo` | Meteorological data matching status | Category |

Missing observations are preserved. Missing pollution concentrations are not replaced with zero.

## 8. Automated tests

Three automated tests verify the pollution preparation function:

| Test | Purpose |
|---|---|
| `test_preparer_pollution_rejette_doublons` | Checks that duplicate observations are rejected |
| `test_preparer_pollution_valeurs_manquantes` | Checks that missing values are correctly identified |
| `test_preparer_pollution_conversion_numerique` | Checks that textual concentrations are converted into numbers |

Run the tests with:

```bash
uv run pytest
```

Expected result:

```text
3 passed
```

For Conda users:

```bash
pytest
```

## 9. Code quality

Check the Python code using Ruff:

```bash
uv run ruff check
```

Format the code:

```bash
uv run ruff format
```