import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import Normalize

NOMS_STATIONS = {
    "FR03006": "Rabatau",
    "FR03014": "Saint Louis",
    "FR03043": "Longchamp",
    "FR03044": "Plombières",
    "FR03053": "L2 Kaddouz",
}
def tracer_comparaison_vent(vitesses, fichier_sortie):
    marseille = vitesses["13055029"]
    marignane = vitesses["13054001"]

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Les distributions cumulées évitent un choix arbitraire de classes.
    for valeurs, nom in [
        (marseille, "Marseille"),
        (marignane, "Marignane"),
    ]:
        valeurs_triees = valeurs.sort_values().to_numpy(dtype=float)
        proportions = (
            np.arange(1, len(valeurs_triees) + 1)
            / len(valeurs_triees)
        )

        axes[0].step(
            valeurs_triees,
            proportions,
            where="post",
            label=nom,
        )

    axes[0].set(
        xlabel="Vitesse du vent (m/s)",
        ylabel="Proportion cumulée",
        title="Distribution des vitesses",
    )
    axes[0].legend()
    axes[0].grid(alpha=0.2)

    # Représenter les effectifs pour éviter la superposition des points.
    densite = axes[1].hexbin(
        marseille.to_numpy(dtype=float),
        marignane.to_numpy(dtype=float),
        gridsize=35,
        mincnt=1,
        bins="log",
        cmap="viridis",
    )

    maximum = float(max(marseille.max(), marignane.max()))
    axes[1].plot(
        [0, maximum], [0, maximum],
        linestyle="--", color="black", label="Vitesses égales",
    )

    axes[1].set(
        xlabel="Marseille — vitesse (m/s)",
        ylabel="Marignane — vitesse (m/s)",
        title="Comparaison aux mêmes heures",
        xlim=(0, maximum),
        ylim=(0, maximum),
    )
    axes[1].set_aspect("equal", adjustable="box")
    axes[1].legend()

    fig.colorbar(
        densite,
        ax=axes[1],
        label="Nombre d’heures par cellule — échelle logarithmique",
    )

    fig.suptitle(
        f"Comparaison des stations météo — {len(vitesses):,} heures communes"
        .replace(",", " ")
    )
    fig.tight_layout()
    fig.savefig(fichier_sortie, dpi=300, bbox_inches="tight")

    return fig


def tracer_correlations_vent(correlations, fichier_sortie):
    selection = correlations.loc[
        correlations["variable_meteo"].eq("vitesse_vent_ms")
    ]

    periodes = ["Année", "Hiver", "Printemps", "Été", "Automne"]

    coefficients = selection.pivot(
        index=["id_station", "polluant"],
        columns="periode",
        values="rho_spearman",
    ).reindex(columns=periodes).astype("float64")

    couverture = selection.pivot(
        index=["id_station", "polluant"],
        columns="periode",
        values="couverture_paires_pct",
    ).reindex(
        index=coefficients.index,
        columns=periodes,
    ).astype("float64")

    annotations = coefficients.copy().astype(object)

    for ligne in coefficients.index:
        for periode in periodes:
            rho = coefficients.loc[ligne, periode]
            taux = couverture.loc[ligne, periode]

            annotations.loc[ligne, periode] = (
                f"{rho:+.2f}\n{taux:.1f} %"
                if pd.notna(rho) else ""
            )
    polluants = {"no2_ug_m3": "NO₂", "pm10_ug_m3": "PM10"}

    etiquettes = [
        f"{NOMS_STATIONS.get(station, station)} — {polluants[polluant]}"
        for station, polluant in coefficients.index
    ]

    fig, ax = plt.subplots(figsize=(10, 8))

    sns.heatmap(
        coefficients,
        annot=annotations.to_numpy(),
        fmt="",
        cmap="RdBu_r",
        center=0,
        vmin=-1,
        vmax=1,
        linewidths=0.5,
        yticklabels=etiquettes,
        cbar_kws={"label": "Coefficient de Spearman"},
        ax=ax,
    )

    ax.set_title(
        "Associations entre concentrations et vitesse du vent à Marignane\n"
        "Coefficient de Spearman ; couverture des paires en seconde ligne"
    )
    ax.set_xlabel("Période")
    ax.set_ylabel("")
    ax.tick_params(axis="y", rotation=0)

    fig.tight_layout()
    fig.savefig(fichier_sortie, dpi=300, bbox_inches="tight")

    return fig
def tracer_cartes_polaires(
    statistiques,
    bornes_vitesse,
    nom_polluant,
    fichier_sortie,
    effectif_min=30,
):

    stations = sorted(statistiques["id_station"].unique())
    bornes = np.asarray(bornes_vitesse, dtype=float)

    # Bornes angulaires : le secteur Nord chevauche 0°
    angles = np.deg2rad(np.arange(-22.5, 360, 45))

    medianes_affichees = statistiques.loc[
        statistiques["effectif"].ge(effectif_min), "mediane"
    ].dropna()

    if medianes_affichees.empty:
        raise ValueError("Aucune cellule ne satisfait l’effectif minimal.")

    # Même échelle pour les cinq stations d’un même polluant.
    maximum = float(medianes_affichees.max())
    norme = Normalize(vmin=0, vmax=maximum if maximum > 0 else 1)

    palette = plt.get_cmap("viridis").copy()
    palette.set_bad("#dddddd")

    nombre_colonnes = 3
    nombre_lignes = int(np.ceil(len(stations) / nombre_colonnes))

    fig, axes = plt.subplots(
        nombre_lignes,
        nombre_colonnes,
        figsize=(14, 5 * nombre_lignes),
        subplot_kw={"projection": "polar"},
        squeeze=False,
        layout="constrained",
    )

    axes_utilises = []

    for ax, station in zip(axes.flat, stations):
        selection = statistiques.loc[
            statistiques["id_station"].eq(station)
        ]

        medianes = selection.pivot(
            index="classe_vitesse",
            columns="secteur",
            values="mediane",
        ).reindex(
            index=range(len(bornes) - 1),
            columns=range(8),
        )

        effectifs = selection.pivot(
            index="classe_vitesse",
            columns="secteur",
            values="effectif",
        ).reindex(
            index=medianes.index,
            columns=medianes.columns,
        )

        valeurs = medianes.to_numpy(dtype=float)

        masque = (
            effectifs.to_numpy(dtype=float) < effectif_min
        ) | ~np.isfinite(valeurs)

        matrice = np.ma.array(valeurs, mask=masque)

        ax.grid(False)

        image = ax.pcolormesh(
            angles,
            bornes,
            matrice,
            cmap=palette,
            norm=norme,
            shading="flat",
        )

        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)

        ax.set_thetagrids(
            np.arange(0, 360, 45),
            ["N", "NE", "E", "SE", "S", "SO", "O", "NO"],
        )

        ax.set_ylim(0, bornes[-1])
        ax.set_yticks(bornes[1:])
        ax.set_rlabel_position(67.5)
        ax.grid(alpha=0.25)

        n_total = int(selection["effectif"].sum())
        n_affiche = int(
            selection.loc[
                selection["effectif"].ge(effectif_min), "effectif"
            ].sum()
        )

        ax.set_title(
            f"{NOMS_STATIONS.get(station, station)}\n"
            f"{n_affiche} h dans les cellules affichées / {n_total} h classées",
            fontsize=10,
            pad=20,
        )

        axes_utilises.append(ax)

    for ax in list(axes.flat)[len(stations):]:
        ax.set_visible(False)

    fig.colorbar(
        image,
        ax=axes_utilises,
        shrink=0.8,
        label=f"Médiane de {nom_polluant} (µg/m³)",
    )

    fig.suptitle(
        f"{nom_polluant} selon le vent à Marignane — 2025\n"
        f"Rayon : vitesse en m/s ; gris : moins de {effectif_min} observations\n"
        f"Centre blanc : vitesses inférieures à {bornes[0]:g} m/s non représentées",
        fontsize=13,
    )

    fig.savefig(fichier_sortie, dpi=300, bbox_inches="tight")
    return fig

def tracer_cercles_acp(resultats_acp, fichier_sortie):
    styles = {
        "no2_ug_m3": ("NO₂", "#d55e00"),
        "pm10_ug_m3": ("PM10", "#cc79a7"),
        "vitesse_vent_ms": ("Vent", "#0072b2"),
        "temperature_c": ("Température", "#009e73"),
        "precipitation_mm": ("Pluie", "#555555"),
    }

    nombre = len(resultats_acp)
    lignes = int(np.ceil(nombre / 3))

    fig, axes = plt.subplots(
        lignes, 3,
        figsize=(15, 5 * lignes),
        squeeze=False,
        constrained_layout=True,
    )

    for ax, (station, resultat) in zip(
        axes.flat, resultats_acp.items()
    ):
        correlations = resultat["correlations"]
        variance = resultat["variance"].set_index("axe")[
            "variance_expliquee_pct"
        ]

        # Le cercle unité délimite les corrélations possibles.
        ax.add_patch(
            plt.Circle(
                (0, 0), 1,
                fill=False,
                color="gray",
                linewidth=1,
            )
        )

        ax.axhline(0, color="gray", linewidth=0.7)
        ax.axvline(0, color="gray", linewidth=0.7)

        for variable, (libelle, couleur) in styles.items():
            x = correlations.loc[variable, "CP1"]
            y = correlations.loc[variable, "CP2"]

            ax.annotate(
                "",
                xy=(x, y),
                xytext=(0, 0),
                arrowprops={
                    "arrowstyle": "->",
                    "color": couleur,
                    "lw": 1.8,
                },
            )

            ax.annotate(
                libelle,
                xy=(x, y),
                xytext=(6 if x >= 0 else -6, 5 if y >= 0 else -10),
                textcoords="offset points",
                ha="left" if x >= 0 else "right",
                color=couleur,
                fontsize=10,
            )

        cumul = variance["CP1"] + variance["CP2"]
        effectif = len(resultat["scores"])

        ax.set_title(
            f"{NOMS_STATIONS.get(station, station)}\n"
            f"{effectif:,} heures — plan : {cumul:.1f} %"
        )
        ax.set_xlabel(f"CP1 ({variance['CP1']:.1f} %)")
        ax.set_ylabel(f"CP2 ({variance['CP2']:.1f} %)")
        ax.set_xlim(-1.25, 1.25)
        ax.set_ylim(-1.25, 1.25)
        ax.set_aspect("equal")
        ax.grid(alpha=0.15)

    for ax in list(axes.flat)[nombre:]:
        ax.set_visible(False)

    fig.suptitle(
        "ACP par station — cercles des corrélations\n"
        "NO₂, PM10 et météorologie à Marignane — 2025",
        fontsize=15,
    )

    fig.savefig(fichier_sortie, dpi=300, bbox_inches="tight")
    return fig

def tracer_evenement_pollution(table, evenement, fichier_sortie, marge_heures=48):

    debut = pd.to_datetime(evenement["debut_utc"], utc=True)
    fin = pd.to_datetime(evenement["fin_utc"], utc=True)

    if pd.isna(debut) or pd.isna(fin) or fin <= debut:
        raise ValueError("Dates de l'événement absentes ou incohérentes.")

    marge = pd.Timedelta(hours=marge_heures)
    borne_debut, borne_fin = debut - marge, fin + marge

    extrait = table.loc[
        table["date_heure_utc"].ge(borne_debut)
        & table["date_heure_utc"].lt(borne_fin)
    ].copy()

    if extrait.empty:
        raise ValueError("Aucune observation dans la fenêtre sélectionnée.")

    if extrait.duplicated(["id_station", "date_heure_utc"]).any():
        raise ValueError("Plusieurs observations pour une station et une heure.")

    # Grille régulière : les heures absentes doivent apparaître comme
    # des interruptions de courbe, sans être reliées artificiellement.
    grille = pd.date_range(
        borne_debut.floor("h"),
        borne_fin.ceil("h"),
        freq="h",
        inclusive="left",
    )

    pm10 = extrait.pivot(
        index="date_heure_utc",
        columns="id_station",
        values="pm10_ug_m3",
    ).reindex(grille)


    # La météo commune est répétée pour chaque station de pollution.
    # Vérifier cette cohérence avant de garder une seule ligne par heure.
    colonnes_vent = ["vitesse_vent_ms", "direction_analyse_deg"]

    coherence = extrait.groupby("date_heure_utc")[colonnes_vent].nunique(
        dropna=False
    )
    if coherence.gt(1).any().any():
        raise ValueError("Données météo différentes pour une même heure.")

    vent = (
        extrait
        .drop_duplicates("date_heure_utc")
        .set_index("date_heure_utc")[colonnes_vent]
        .reindex(grille)
    )

    fig, axes = plt.subplots(
        3, 1,
        figsize=(14, 9),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1, 1]},
        constrained_layout=True,
    )

    for station in pm10.columns:
        axes[0].plot(
            pm10.index,
            pm10[station],
            label=NOMS_STATIONS.get(station, station),
            linewidth=1,
            alpha=0.85,
        )

    axes[0].set_ylabel("PM10 (µg/m³)")
    axes[0].legend(ncol=3, fontsize=9, loc="upper right")

    axes[1].plot(
        vent.index,
        vent["vitesse_vent_ms"],
        color="#0072b2",
        linewidth=1,
    )
    axes[1].set_ylabel("Vent (m/s)")

    axes[2].scatter(
        vent.index,
        vent["direction_analyse_deg"],
        color="#555555",
        s=9,
        alpha=0.7,
    )
    axes[2].set_yticks(
        [0, 90, 180, 270, 360],
        labels=["N", "E", "S", "O", "N"],
    )
    axes[2].set_ylim(-10, 370)
    axes[2].set_ylabel("Direction")
    axes[2].set_xlabel("Date et heure (UTC)")

    for ax in axes:
        ax.axvspan(debut, fin, color="#e69f00", alpha=0.15)
        ax.set_xlim(borne_debut, borne_fin)
        ax.grid(alpha=0.2)

    repere = mdates.AutoDateLocator(minticks=5, maxticks=10)
    axes[2].xaxis.set_major_locator(repere)
    axes[2].xaxis.set_major_formatter(
        mdates.DateFormatter("%d/%m\n%H:%M", tz=debut.tzinfo)
    )

    fig.suptitle(
        f"{evenement['titre']}\n"
        "Zone colorée : période documentée par AtmoSud — "
        "vent mesuré à Marignane",
        fontsize=13,
    )

    fig.savefig(fichier_sortie, dpi=300, bbox_inches="tight")
    return fig