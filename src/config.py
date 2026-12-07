
from pathlib import Path
# Dossier principal
ROOT = Path(__file__).resolve().parents[1]
BRUTES = ROOT / "data" / "brutes"
INTERMEDIAIRES = ROOT / "data" / "intermediaires"
PREPAREES = ROOT / "data" / "preparees"
FIGURES = ROOT / "resultats" / "figures"
TABLEAUX = ROOT / "resultats" / "tableaux"

# Période d'étude 
DEBUT_UTC = "2025-01-01T00:00:00Z"
FIN_EXCLUE_UTC = "2026-01-01T00:00:00Z"
# Stations et définition opérationnelle du vent
STATIONS_AIR = []
# Station principale : Marignane
STATION_METEO = "13054001"

# Station Marseille
STATION_METEO_COMPARAISON = "13055029"
SEUIL_VENT_M_S = None


def creer_dossiers():

    for dossier in (BRUTES, INTERMEDIAIRES, PREPAREES, FIGURES, TABLEAUX):
        dossier.mkdir(parents=True, exist_ok=True)
