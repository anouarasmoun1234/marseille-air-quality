import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


def comparer_vitesses_meteo(meteo):
   #Comparer les vitesses de vent sur les heures communes aux stations
    vitesses = meteo.pivot(
        index="date_heure_utc",
        columns="NUM_POSTE",
        values="vitesse_vent_ms",
    ).sort_index()
    communes = vitesses.dropna()

    if communes.empty:
        raise ValueError("Aucune heure commune avec une vitesse renseignée.")

    resume = communes.describe(
        percentiles=[0.25, 0.5, 0.75, 0.95]
    ).T

    resume = resume.rename(columns={
        "count": "heures_communes",
        "mean": "moyenne_ms",
        "std": "ecart_type_ms",
        "min": "minimum_ms",
        "25%": "q25_ms",
        "50%": "mediane_ms",
        "75%": "q75_ms",
        "95%": "q95_ms",
        "max": "maximum_ms",
    })

    correlation = communes.corr(method="spearman")

    return communes, resume, correlation
def resumer_directions(meteo, seuil_vent_faible=0.5):
    if seuil_vent_faible <= 0:
        raise ValueError("Le seuil de vent faible doit être positif.")

    secteurs = np.array(["N", "NE", "E", "SE", "S", "SO", "O", "NO"])
    ordre = [
        "N", "NE", "E", "SE", "S", "SO", "O", "NO",
        "Vent faible", "Direction manquante", "Vitesse manquante",
    ]

    table = meteo.copy()
    vitesse = table["vitesse_vent_ms"]
    direction = table["direction_vent_deg"]
    # Ne pas attribuer une direction aux vents faibles ou inconnus
    table["categorie_vent"] = "Vitesse manquante"

    faible = vitesse.notna() & (vitesse < seuil_vent_faible)
    mesurable = vitesse.notna() & (vitesse >= seuil_vent_faible)

    table.loc[faible, "categorie_vent"] = "Vent faible"
    table.loc[
        mesurable & direction.isna(), "categorie_vent"
    ] = "Direction manquante"

    exploitable = mesurable & direction.notna()
    # Le modulo traite correctement la continuité entre 360° et 0°
    angles = direction.loc[exploitable].to_numpy(dtype=float) % 360
    indices = np.floor(((angles + 22.5) % 360) / 45).astype(int)

    table.loc[exploitable, "categorie_vent"] = secteurs[indices]

    effectifs = pd.crosstab(
        table["NUM_POSTE"],
        table["categorie_vent"],
    ).reindex(columns=ordre, fill_value=0)

    # Les catégories manquantes restent dans le dénominateur.
    pourcentages = effectifs.div(effectifs.sum(axis=1), axis=0) * 100

    return effectifs, pourcentages
def decrire_concentrations(table):
    donnees = table.melt(
        id_vars=["id_station", "date_heure_utc"],
        value_vars=["no2_ug_m3", "pm10_ug_m3"],
        var_name="polluant",
        value_name="concentration",
    )

    resume = (
        donnees.groupby(["id_station", "polluant"])
        .agg(
            heures_total=("concentration", "size"),
            valeurs_presentes=("concentration", "count"),
            minimum=("concentration", "min"),
            q01=("concentration", lambda x: x.quantile(0.01)),
            q25=("concentration", lambda x: x.quantile(0.25)),
            mediane=("concentration", "median"),
            moyenne=("concentration", "mean"),
            q75=("concentration", lambda x: x.quantile(0.75)),
            q99=("concentration", lambda x: x.quantile(0.99)),
            maximum=("concentration", "max"),
            ecart_type=("concentration", "std"),
            valeurs_negatives=("concentration", lambda x: (x < 0).sum()),
            valeurs_nulles_zero=("concentration", lambda x: (x == 0).sum()),
        )
    )

    resume["valeurs_manquantes"] = (
        resume["heures_total"] - resume["valeurs_presentes"]
    )

    return resume


def calculer_correlations_spearman(table):
    polluants = ["no2_ug_m3", "pm10_ug_m3"]
    variables_meteo = [
        "vitesse_vent_ms",
        "temperature_c",
        "precipitation_mm",
    ]

    resultats = []

    for station, groupe_station in table.groupby("id_station"):
        groupes = [("Année", groupe_station)]
        groupes.extend(
            groupe_station.groupby("saison", observed=True)
        )
        for periode, groupe in groupes:
            for polluant in polluants:
                for variable in variables_meteo:
                    paires = groupe[
                        [polluant, variable]
                    ].dropna()

                    n = len(paires)
                    # Une corrélation n’est pas définie si une variable
                
                    if n < 3:
                        rho = float("nan")
                        statut = "Effectif insuffisant"
                    elif (
                        paires[polluant].nunique() < 2
                        or paires[variable].nunique() < 2
                    ):
                        rho = float("nan")
                        statut = "Variable constante"
                    else:
                        # Spearman = corrélation de Pearson des rangs
                        rangs = paires.rank(method="average")
                        rho = rangs[polluant].corr(rangs[variable])
                        statut = "Calculé"

                    resultats.append({
                        "id_station": station,
                        "periode": str(periode),
                        "polluant": polluant,
                        "variable_meteo": variable,
                        "rho_spearman": rho,
                        "nombre_paires": n,
                        "heures_periode": len(groupe),
                        "couverture_paires_pct": (
                            100 * n / len(groupe)
                        ),
                        "statut": statut,
                    })

    return pd.DataFrame(resultats)

def calculer_statistiques_polaires(table, polluant, bornes_vitesse): #Résumer un polluant par station, classe de vitesse et secteur du vent.
    bornes = np.asarray(bornes_vitesse, dtype=float)

    if (
        len(bornes) < 2
        or not np.isfinite(bornes).all()
        or not (np.diff(bornes) > 0).all()
    ):
        raise ValueError("Les bornes doivent être finies et croissantes.")

    colonnes = [
        "id_station",
        "vitesse_vent_ms",
        "direction_analyse_deg",
        polluant,
    ]

    donnees = table[colonnes].dropna().copy()

    if donnees.empty:
        raise ValueError("Aucune observation complète pour cette carte.")

    # Ne pas exclure silencieusement les vitesses hors des classes choisies
    hors_classes = (
        donnees["vitesse_vent_ms"].lt(bornes[0])
        | donnees["vitesse_vent_ms"].ge(bornes[-1])
    )

    if hors_classes.any():
        raise ValueError(
            "Certaines vitesses sont hors des classes : adapter les bornes."
        )

    # Huit secteurs centrés sur N, NE, E, SE, S, SO, O et NO.
    angles = donnees["direction_analyse_deg"].to_numpy(dtype=float) % 360

    donnees["secteur"] = np.floor(
        ((angles + 22.5) % 360) / 45
    ).astype(int)

    donnees["classe_vitesse"] = pd.cut(
        donnees["vitesse_vent_ms"],
        bins=bornes,
        right=False,
        labels=False,
    )

    statistiques = (
        donnees.groupby(
            ["id_station", "classe_vitesse", "secteur"]
        )[polluant]
        .agg(
            effectif="count",
            mediane="median",
            q25=lambda x: x.quantile(0.25),
            q75=lambda x: x.quantile(0.75),
        )
    )
    grille = pd.MultiIndex.from_product(
        [
            sorted(table["id_station"].unique()),
            range(len(bornes) - 1),
            range(8),
        ],
        names=["id_station", "classe_vitesse", "secteur"],
    )

    statistiques = statistiques.reindex(grille)
    statistiques["effectif"] = (
        statistiques["effectif"].fillna(0).astype(int)
    )

    return statistiques.reset_index()


def comparer_regimes_vent(table):#Comparer les concentrations entre les deux régimes de vent.
    regimes = ["Autres conditions", "N/NO soutenu"]
    donnees = table.loc[
        table["regime_vent"].isin(regimes)
    ].copy()

    donnees = donnees.melt(
        id_vars=["id_station", "saison", "regime_vent"],
        value_vars=["no2_ug_m3", "pm10_ug_m3"],
        var_name="polluant",
        value_name="concentration",
    )

    resume = (
        donnees.groupby(
            ["id_station", "saison", "polluant", "regime_vent"],
            observed=True,
        )
        .agg(
            heures_regime=("concentration", "size"),
            effectif=("concentration", "count"),
            q25=("concentration", lambda x: x.quantile(0.25)),
            mediane=("concentration", "median"),
            q75=("concentration", lambda x: x.quantile(0.75)),
            q90=("concentration", lambda x: x.quantile(0.90)),
        )
        .reset_index()
    )

    resume["couverture_pct"] = (
        100 * resume["effectif"] / resume["heures_regime"]
    )

    index = ["id_station", "saison", "polluant"]

    medianes = resume.pivot(
        index=index,
        columns="regime_vent",
        values="mediane",
    ).reindex(columns=regimes)

    effectifs = resume.pivot(
        index=index,
        columns="regime_vent",
        values="effectif",
    ).reindex(columns=regimes)

    couvertures = resume.pivot(
        index=index,
        columns="regime_vent",
        values="couverture_pct",
    ).reindex(columns=regimes)

    comparaison = pd.DataFrame(index=medianes.index)

    comparaison["n_autres"] = (
        effectifs["Autres conditions"].fillna(0).astype(int)
    )
    comparaison["n_n_no"] = (
        effectifs["N/NO soutenu"].fillna(0).astype(int)
    )

    comparaison["couverture_autres_pct"] = couvertures["Autres conditions"]
    comparaison["couverture_n_no_pct"] = couvertures["N/NO soutenu"]

    comparaison["mediane_autres"] = medianes["Autres conditions"]
    comparaison["mediane_n_no"] = medianes["N/NO soutenu"]

    comparaison["difference_medianes"] = (
        comparaison["mediane_n_no"] - comparaison["mediane_autres"]
    )

    # Avertissement descriptif, sans prétendre garantir la fiabilité.
    comparaison["faible_effectif"] = (
        comparaison["n_autres"].lt(30)
        | comparaison["n_n_no"].lt(30)
    )

    return resume, comparaison.reset_index()



def calculer_acp_par_station(table, variables):
    #Calculer une ACP centrée-réduite indépendante pour chaque station
    resultats = {}
    bilans = []
    axes = [f"CP{i + 1}" for i in range(len(variables))]

    for station, groupe in table.groupby("id_station", sort=True):
        observations = (
            groupe.dropna(subset=variables)
            .sort_values("date_heure_utc")
            .copy()
            .reset_index(drop=True)
        )

        X = observations[variables].astype("float64")

        if len(X) <= len(variables):
            raise ValueError(f"{station} : trop peu d'observations complètes.")

        if not np.isfinite(X.to_numpy()).all():
            raise ValueError(f"{station} : présence de valeurs infinies.")

        constantes = X.columns[X.nunique().le(1)].tolist()
        if constantes:
            raise ValueError(
                f"{station} : variables constantes : {constantes}"
            )
        standardisation = StandardScaler()
        Z = standardisation.fit_transform(X)

        # Conserver tous les axes pour évaluer la perte d'information
        modele = PCA(n_components=len(variables), svd_solver="full")
        coordonnees = modele.fit_transform(Z)

        scores = observations[
            ["date_heure_utc", "id_station", "saison"]
        ].copy()

        scores[axes] = coordonnees

        # Corrélations de Pearson calculées directement entre les
        # variables standardisées et les coordonnées sur chaque axe.
              # Calculer la corrélation entre chaque variable et chaque axe.
        correlations = pd.DataFrame(
            np.nan,
            index=variables,
            columns=axes,
        )

        for j, variable in enumerate(variables):
            for k, axe in enumerate(axes):
                # Une variance presque nulle rend l’axe inexploitable.
                if modele.explained_variance_[k] > 1e-12:
                    correlations.loc[variable, axe] = np.corrcoef(
                        Z[:, j],
                        coordonnees[:, k],
                    )[0, 1]

        correlations.index.name = "variable"

        # Pour une ACP centrée-réduite, les coefficients des vecteurs
        # propres au carré donnent les contributions à chaque axe.
        contributions = pd.DataFrame(
            100 * modele.components_.T ** 2,
            index=variables,
            columns=axes,
        )
        contributions.index.name = "variable"

        variance_pct = 100 * modele.explained_variance_ratio_

        bilan = pd.DataFrame({
            "id_station": station,
            "axe": axes,
            "effectif": len(X),
            "variance_expliquee_pct": variance_pct,
            "variance_cumulee_pct": np.cumsum(variance_pct),
        })
        bilans.append(bilan)

        resultats[station] = {
            "modele": modele,
            "standardisation": standardisation,
            "scores": scores,
            "correlations": correlations,
            "contributions_pct": contributions,
            "variance": bilan,
        }

    return resultats, pd.concat(bilans, ignore_index=True)