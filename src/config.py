"""Read the project settings from config.toml."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.toml"


@dataclass(frozen=True)
class Config:
    data_dir: Path
    brutes: Path
    frozen: Path
    intermediaires: Path
    preparees: Path
    figures: Path
    tableaux: Path
    url_stations: str
    url_mesures: str
    url_catalogue_meteo: str
    url_incidents: str
    url_robots: str
    debut_utc: str
    fin_exclue_utc: str
    stations_air: tuple[str, ...]
    station_test: str
    station_meteo: str
    station_meteo_comparaison: str
    seuil_vent_faible_ms: float
    seuil_comparaison_ms: float
    seuils_sensibilite_ms: tuple[float, ...]


def load_config(path: Path | None = None) -> Config:
    """Load the settings from config.toml."""

    path = path or DEFAULT_CONFIG_PATH

    with open(path, "rb") as file:
        raw = tomllib.load(file)

    paths = raw["paths"]
    sources = raw["sources"]
    period = raw["period"]
    stations = raw["stations"]
    thresholds = raw["thresholds"]

    data_dir = Path(os.environ.get("DATA_DIR") or paths["data_dir"])

    if not data_dir.is_absolute():
        data_dir = path.parent / data_dir

    resultats_dir = path.parent / paths["resultats_dir"]

    return Config(
        data_dir=data_dir,
        brutes=data_dir / paths["brutes"],
        frozen=data_dir / paths["frozen"],
        intermediaires=data_dir / paths["intermediaires"],
        preparees=data_dir / paths["preparees"],
        figures=resultats_dir / paths["figures"],
        tableaux=resultats_dir / paths["tableaux"],
        url_stations=sources["url_stations"],
        url_mesures=sources["url_mesures"],
        url_catalogue_meteo=sources["url_catalogue_meteo"],
        url_incidents=sources["url_incidents"],
        url_robots=sources["url_robots"],
        debut_utc=period["debut_utc"],
        fin_exclue_utc=period["fin_exclue_utc"],
        stations_air=tuple(stations["air"]),
        station_test=stations["station_test"],
        station_meteo=stations["meteo"],
        station_meteo_comparaison=stations["meteo_comparaison"],
        seuil_vent_faible_ms=float(thresholds["vent_faible_ms"]),
        seuil_comparaison_ms=float(thresholds["comparaison_ms"]),
        seuils_sensibilite_ms=tuple(thresholds["sensibilite_ms"]),
    )


# Compatibility with existing scripts and notebook.

CONFIG = load_config()

ROOT = PROJECT_ROOT

BRUTES = CONFIG.brutes
FROZEN = CONFIG.frozen
INTERMEDIAIRES = CONFIG.intermediaires
PREPAREES = CONFIG.preparees
FIGURES = CONFIG.figures
TABLEAUX = CONFIG.tableaux

DEBUT_UTC = CONFIG.debut_utc
FIN_EXCLUE_UTC = CONFIG.fin_exclue_utc

URL_STATIONS = CONFIG.url_stations
URL_MESURES = CONFIG.url_mesures
URL_CATALOGUE_METEO = CONFIG.url_catalogue_meteo
URL_INCIDENTS = CONFIG.url_incidents
URL_ROBOTS = CONFIG.url_robots

STATIONS_AIR = list(CONFIG.stations_air)
STATION_TEST = CONFIG.station_test
STATION_METEO = CONFIG.station_meteo
STATION_METEO_COMPARAISON = CONFIG.station_meteo_comparaison

SEUIL_VENT_FAIBLE_MS = CONFIG.seuil_vent_faible_ms
SEUIL_COMPARAISON_MS = CONFIG.seuil_comparaison_ms
SEUILS_SENSIBILITE = list(CONFIG.seuils_sensibilite_ms)

# Existing placeholder, kept until its usage is checked.
SEUIL_VENT_M_S = None


def creer_dossiers():
    for dossier in (
        BRUTES,
        FROZEN,
        INTERMEDIAIRES,
        PREPAREES,
        FIGURES,
        TABLEAUX,
    ):
        dossier.mkdir(parents=True, exist_ok=True)
