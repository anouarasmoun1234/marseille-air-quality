import numpy as np
import pandas as pd


def inventorier_stations_meteo(fichier, debut, fin):

    # Lire les variables utiles et comparer la disponibilité par station
    colonnes = [
        "NUM_POSTE",
        "NOM_USUEL",
        "LAT",
        "LON",
        "ALTI",
        "AAAAMMJJHH",
        "FF",
        "QFF",
        "DD",
        "QDD",
        "T",
        "QT",
        "RR1",
        "QRR1",
    ]

    debut = pd.Timestamp(debut)
    fin = pd.Timestamp(fin)
    morceaux = []

    # Lire le fichier par blocs pour limiter la mémoire utilisée
    for bloc in pd.read_csv(
        fichier,
        sep=";",
        compression="gzip",
        usecols=colonnes,
        dtype={
            "NUM_POSTE": "string",
            "AAAAMMJJHH": "string",
            "QFF": "string",
            "QDD": "string",
            "QT": "string",
            "QRR1": "string",
        },
        chunksize=100_000,
    ):
        bloc["date_heure_utc"] = pd.to_datetime(
            bloc["AAAAMMJJHH"],
            format="%Y%m%d%H",
            utc=True,
            errors="raise",
        )

        dans_periode = (bloc["date_heure_utc"] >= debut) & (bloc["date_heure_utc"] < fin)

        morceaux.append(bloc.loc[dans_periode].copy())

    meteo = pd.concat(morceaux, ignore_index=True)

    if meteo.empty:
        raise ValueError("Aucune observation météo dans la période demandée.")

    # Une seule observation est attendue par station et par heure.
    cles = ["NUM_POSTE", "date_heure_utc"]
    if meteo.duplicated(cles).any():
        raise ValueError("Doublons station/heure à examiner")

    grille = pd.date_range(debut, fin, freq="h", inclusive="left")

    if not meteo["date_heure_utc"].isin(grille).all():
        raise ValueError("Horodatages manquants ou hors grille horaire.")

    for variable in ["LAT", "LON", "ALTI", "FF", "DD", "T", "RR1"]:
        meteo[variable] = pd.to_numeric(meteo[variable], errors="raise")

    # Ne pas masquer un changement de localisation pendant la période.
    metadata = ["NOM_USUEL", "LAT", "LON", "ALTI"]
    variations = meteo.groupby("NUM_POSTE")[metadata].nunique(dropna=False)

    if variations.gt(1).any().any():
        raise ValueError(
            "Métadonnées variables pour certaines stations : "
            "examiner les changements avant de poursuivre."
        )

    meteo["vent_renseigne"] = meteo["FF"].notna() & meteo["DD"].notna()

    inventaire = (
        meteo.groupby("NUM_POSTE")
        .agg(
            nom=("NOM_USUEL", "first"),
            latitude=("LAT", "first"),
            longitude=("LON", "first"),
            altitude_m=("ALTI", "first"),
            heures_recues=("date_heure_utc", "nunique"),
            heures_vitesse=("FF", "count"),
            heures_direction=("DD", "count"),
            heures_vent_complet=("vent_renseigne", "sum"),
            heures_temperature=("T", "count"),
            heures_pluie=("RR1", "count"),
        )
        .reset_index()
    )

    inventaire["heures_attendues"] = len(grille)

    for variable in ["vitesse", "direction", "vent_complet", "temperature", "pluie"]:
        inventaire[f"disponibilite_{variable}_pct"] = (
            100 * inventaire[f"heures_{variable}"] / len(grille)
        ).round(1)

    return meteo, inventaire


def preparer_qualite_meteo(meteo, stations):

    # Filtrer les variables météo selon leur qualité et des contrôles

    table = meteo.loc[meteo["NUM_POSTE"].isin(stations)].copy()

    absentes = set(stations) - set(table["NUM_POSTE"].unique())
    if absentes:
        raise ValueError(f"Stations absentes : {sorted(absentes)}")

    correspondances = {
        "FF": ("QFF", "vitesse_vent_ms"),
        "DD": ("QDD", "direction_vent_deg"),
        "T": ("QT", "temperature_c"),
        "RR1": ("QRR1", "precipitation_mm"),
    }

    bilan = []

    for variable, (qualite, sortie) in correspondances.items():
        valeurs = pd.to_numeric(table[variable], errors="raise")
        codes = pd.to_numeric(table[qualite], errors="raise")
        codes_inconnus = codes.notna() & ~codes.isin([0, 1, 2, 9])
        if codes_inconnus.any():
            raise ValueError(
                f"{qualite} : codes inconnus {codes.loc[codes_inconnus].unique().tolist()}"
            )

        qualite_acceptee = codes.isin([0, 1])

        # Contrôles élémentaires
        coherence = valeurs.notna() & ~valeurs.isin([float("inf"), float("-inf")])

        if variable in ["FF", "RR1"]:
            coherence &= valeurs >= 0

        elif variable == "DD":
            coherence &= valeurs.between(0, 360)

        retenue = qualite_acceptee & coherence

        # Préserver la valeur brute et créer une version filtrée
        table[sortie] = valeurs.where(retenue)

        for station, groupe in table.groupby("NUM_POSTE"):
            index = groupe.index
            presentes = valeurs.loc[index].notna()
            qualite_ok = qualite_acceptee.loc[index]

            bilan.append(
                {
                    "NUM_POSTE": station,
                    "variable": variable,
                    "heures_recues": len(groupe),
                    "valeurs_brutes_presentes": int(presentes.sum()),
                    "exclues_qualite": int((presentes & ~qualite_ok).sum()),
                    "exclues_coherence_apres_qualite": int(
                        (qualite_ok & presentes & ~coherence.loc[index]).sum()
                    ),
                    "valeurs_retenues": int(retenue.loc[index].sum()),
                }
            )

    return table, pd.DataFrame(bilan)


def integrer_pollution_meteo(pollution, meteo, stations_air, station_meteo, debut, fin):
    debut = pd.Timestamp(debut)
    fin = pd.Timestamp(fin)

    # Préparer les concentrations sans modifier la table d’origine
    air = pollution.loc[
        pollution["id_station"].isin(stations_air)
        & pollution["date_heure_utc"].ge(debut)
        & pollution["date_heure_utc"].lt(fin)
    ].copy()

    cles_air = ["id_station", "nom_polluant", "date_heure_utc"]

    if air.duplicated(cles_air).any():
        raise ValueError("Doublons dans les observations de pollution.")

    if not air["nom_polluant"].isin(["NO2", "PM10"]).all():
        raise ValueError("Polluant inattendu dans la table.")

    # Les deux polluants doivent être exprimés dans la même unité attendue
    unites = air["unite"].astype("string").str.strip()

    if not unites.eq("µg-m3").fillna(False).all():
        raise ValueError("Unités absentes ou inattendues : vérifier la source.")

    valeurs = pd.to_numeric(air["valeur_numerique"], errors="raise")
    valeurs_finies = np.isfinite(valeurs.to_numpy(dtype=float, na_value=np.nan))

    retenues = air["statut_valide"].fillna(False) & valeurs.notna() & valeurs_finies

    air["concentration"] = valeurs.where(retenues)

    # Passer du format long à deux colonnes de concentrations
    concentrations = air.pivot(
        index=["id_station", "date_heure_utc"],
        columns="nom_polluant",
        values="concentration",
    ).reindex(columns=["NO2", "PM10"])

    concentrations = concentrations.rename(
        columns={
            "NO2": "no2_ug_m3",
            "PM10": "pm10_ug_m3",
        }
    )
    concentrations.columns.name = None

    # Conserver toute la grille, même lorsque les concentrations manquent
    heures = pd.date_range(debut, fin, freq="h", inclusive="left")

    grille = pd.MultiIndex.from_product(
        [stations_air, heures],
        names=["id_station", "date_heure_utc"],
    )

    table = concentrations.reindex(grille).reset_index()

    # Préparer une seule observation météorologique par heure
    colonnes_meteo = [
        "date_heure_utc",
        "vitesse_vent_ms",
        "direction_vent_deg",
        "temperature_c",
        "precipitation_mm",
    ]

    meteo_station = meteo.loc[
        meteo["NUM_POSTE"].eq(station_meteo)
        & meteo["date_heure_utc"].ge(debut)
        & meteo["date_heure_utc"].lt(fin),
        colonnes_meteo,
    ].copy()

    if meteo_station.empty:
        raise ValueError("Aucune donnée pour la station météo sélectionnée.")

    if meteo_station["date_heure_utc"].duplicated().any():
        raise ValueError("Plusieurs observations météo pour une même heure.")

    # Une même heure météo peut être associée aux cinq stations de pollution
    table = table.merge(
        meteo_station,
        on="date_heure_utc",
        how="left",
        validate="many_to_one",
        indicator="appariement_meteo",
    )

    table["station_meteo"] = station_meteo

    # Vérifier que la jointure n’a ni multiplié ni supprimé les lignes
    if len(table) != len(grille) or table.duplicated(["id_station", "date_heure_utc"]).any():
        raise ValueError("La structure station/heure a été altérée.")

    return table


def ajouter_variables_exploratoires(table, seuil_vent_faible=0.5):

    # Ajouter les variables temporelles et les secteurs de vent.

    if seuil_vent_faible <= 0:
        raise ValueError("Le seuil de vent faible doit être positif.")

    resultat = table.copy()

    dates = pd.to_datetime(resultat["date_heure_utc"], utc=True, errors="raise")

    if dates.isna().any():
        raise ValueError("Des horodatages sont manquants.")

    # Conserver l’UTC
    resultat["date_heure_utc"] = dates
    resultat["date_heure_locale"] = dates.dt.tz_convert("Europe/Paris")

    calendrier = resultat["date_heure_locale"]

    resultat["mois_local"] = calendrier.dt.month
    resultat["heure_locale"] = calendrier.dt.hour
    resultat["jour_semaine"] = calendrier.dt.dayofweek
    resultat["weekend"] = resultat["jour_semaine"].isin([5, 6])

    saisons = {
        12: "Hiver",
        1: "Hiver",
        2: "Hiver",
        3: "Printemps",
        4: "Printemps",
        5: "Printemps",
        6: "Été",
        7: "Été",
        8: "Été",
        9: "Automne",
        10: "Automne",
        11: "Automne",
    }

    resultat["saison"] = pd.Categorical(
        resultat["mois_local"].map(saisons),
        categories=["Hiver", "Printemps", "Été", "Automne"],
        ordered=True,
    )

    vitesse = resultat["vitesse_vent_ms"]
    direction = resultat["direction_vent_deg"]

    # Préserver la direction originale
    # 360° et 0° correspondent à la même direction.
    resultat["direction_analyse_deg"] = (direction % 360).where(vitesse.ge(seuil_vent_faible))

    resultat["secteur_vent"] = "Vitesse manquante"

    faible = vitesse.notna() & vitesse.lt(seuil_vent_faible)
    non_faible = vitesse.notna() & vitesse.ge(seuil_vent_faible)

    resultat.loc[faible, "secteur_vent"] = "Vent faible"

    resultat.loc[non_faible & direction.isna(), "secteur_vent"] = "Direction manquante"

    exploitable = non_faible & direction.notna()

    secteurs = np.array(["N", "NE", "E", "SE", "S", "SO", "O", "NO"])

    angles = resultat.loc[exploitable, "direction_analyse_deg"].to_numpy(dtype=float)

    indices = np.floor(((angles + 22.5) % 360) / 45).astype(int)

    resultat.loc[exploitable, "secteur_vent"] = secteurs[indices]

    return resultat


def classer_regime_vent(table, seuil_vitesse=5.0):

    # Identifier les heures de vent soutenu N/NO.

    if seuil_vitesse <= 0:
        raise ValueError("Le seuil de vitesse doit être positif.")

    resultat = table.copy()

    vitesse = resultat["vitesse_vent_ms"]
    direction = resultat["direction_vent_deg"] % 360

    regime = pd.Series(
        "Indéterminé",
        index=resultat.index,
        dtype="string",
    )

    # Une vitesse sous le seuil suffit à exclure le régime étudié,
    # même si la direction n’est pas disponible.
    sous_seuil = vitesse.notna() & vitesse.lt(seuil_vitesse)
    regime.loc[sous_seuil] = "Autres conditions"

    vent_soutenu = vitesse.notna() & vitesse.ge(seuil_vitesse)
    classable = vent_soutenu & direction.notna()

    secteur_n_no = direction.ge(292.5) | direction.lt(22.5)

    regime.loc[classable & ~secteur_n_no] = "Autres conditions"
    regime.loc[classable & secteur_n_no] = "N/NO soutenu"

    resultat["regime_vent"] = regime

    return resultat


def preparer_pollution(raw: pd.DataFrame) -> pd.DataFrame:
    """Contrôler et préparer les mesures horaires de pollution."""

    pollution = raw.copy()

    cles = ["id_station", "nom_polluant", "date_heure_utc"]

    doublons = pollution.loc[pollution.duplicated(cles, keep=False)].sort_values(cles)

    if not doublons.empty:
        raise ValueError("Des doublons subsistent : les examiner avant de poursuivre.")

    hors_grille = pollution["date_heure_utc"] != pollution["date_heure_utc"].dt.floor("h")

    if hors_grille.any():
        raise ValueError("Des horodatages ne sont pas alignés sur la grille horaire.")

    pollution["valeur_numerique"] = pd.to_numeric(pollution["valeur"], errors="coerce")

    pollution["valeur_manquante"] = pollution["valeur"].isna()

    pollution["valeur_non_numerique"] = (
        pollution["valeur"].notna() & pollution["valeur_numerique"].isna()
    )

    pollution["statut_valide"] = (
        pollution["validation"]
        .astype("string")
        .str.strip()
        .str.casefold()
        .eq("validée")
        .fillna(False)
    )

    pollution["valeur_numerique_validee"] = (
        pollution["valeur_numerique"].notna() & pollution["statut_valide"]
    )

    return pollution


def identifier_interruptions(table, grille):
    """Identifier les séquences sans valeur numérique validée."""

    interruptions = []

    for (station, polluant), groupe in table.groupby(["id_station", "nom_polluant"]):
        # Reconstituer la grille horaire complète.
        disponible = (
            groupe.set_index("date_heure_utc")["valeur_numerique_validee"]
            .reindex(grille)
            .fillna(False)
            .astype(bool)
        )

        indisponible = ~disponible

        # Identifier les blocs consécutifs.
        blocs = indisponible.ne(indisponible.shift()).cumsum()

        for _, sequence in indisponible.groupby(blocs):
            if not sequence.iloc[0]:
                continue

            interruptions.append(
                {
                    "id_station": station,
                    "nom_polluant": polluant,
                    "debut_utc": sequence.index[0],
                    "fin_exclue_utc": (sequence.index[-1] + pd.Timedelta(hours=1)),
                    "duree_heures": len(sequence),
                }
            )

    colonnes = [
        "id_station",
        "nom_polluant",
        "debut_utc",
        "fin_exclue_utc",
        "duree_heures",
    ]

    return (
        pd.DataFrame(interruptions, columns=colonnes)
        .sort_values("duree_heures", ascending=False)
        .reset_index(drop=True)
    )


def distance_km(lat1, lon1, lat2, lon2):
    """Distance orthodromique approximative, formule de Haversine."""

    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])

    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )

    return 6371 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def expliquer_decision(ligne):
    limites = []

    if not ligne["NO2_periode_compatible"]:
        limites.append("NO₂ absent ou période insuffisante")

    if not ligne["PM10_periode_compatible"]:
        limites.append("PM10 absent ou période insuffisante")

    return "Candidate — couverture réelle à vérifier" if not limites else "; ".join(limites)


def valeurs_distinctes(serie):
    valeurs = sorted(serie.dropna().astype(str).unique())
    return ", ".join(valeurs) if valeurs else "Non renseigné"
