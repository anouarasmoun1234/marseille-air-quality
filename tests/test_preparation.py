import pandas as pd
import pytest

from src.preparation import preparer_pollution


def raw_pollution(rows):
    """Construire une petite table de mesures de pollution."""

    df = pd.DataFrame(
        rows,
        columns=[
            "id_station",
            "nom_polluant",
            "date_heure_utc",
            "valeur",
            "validation",
        ],
    )

    df["date_heure_utc"] = pd.to_datetime(df["date_heure_utc"], utc=True)

    return df


def test_preparer_pollution_rejette_doublons():
    raw = raw_pollution(
        [
            ("FR03043", "NO2", "2025-01-01T00:00:00Z", 20, "validée"),
            ("FR03043", "NO2", "2025-01-01T00:00:00Z", 30, "validée"),
        ]
    )

    with pytest.raises(ValueError, match="doublons"):
        preparer_pollution(raw)


def test_preparer_pollution_valeurs_manquantes():
    raw = raw_pollution(
        [
            ("FR03043", "NO2", "2025-01-01T00:00:00Z", None, "validée"),
        ]
    )

    resultat = preparer_pollution(raw)

    assert bool(resultat.loc[0, "valeur_manquante"])
    assert pd.isna(resultat.loc[0, "valeur_numerique"])
    assert not bool(resultat.loc[0, "valeur_numerique_validee"])


def test_preparer_pollution_conversion_numerique():
    raw = raw_pollution(
        [
            ("FR03043", "PM10", "2025-01-01T00:00:00Z", "25.5", "validée"),
        ]
    )

    resultat = preparer_pollution(raw)

    assert resultat.loc[0, "valeur_numerique"] == 25.5
    assert bool(resultat.loc[0, "valeur_numerique_validee"])
