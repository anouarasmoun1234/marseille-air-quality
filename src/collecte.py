
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser
import pandas as pd
import requests
from bs4 import BeautifulSoup
from .config import BRUTES
URL_MESURES = "https://api.atmosud.org/observations/stations/mesures"
def telecharger_json(session, parametres, tentatives=3):
    for tentative in range(tentatives):
        try:
            reponse = session.get(
                URL_MESURES,
                params=parametres,
                timeout=(15, 120),
            )
            if reponse.status_code in {429, 500, 502, 503, 504}:
                if tentative < tentatives - 1:
                    time.sleep(5 * (tentative + 1))
                    continue

            reponse.raise_for_status()
            return reponse

        except (requests.Timeout, requests.ConnectionError):
            if tentative == tentatives - 1:
                raise

            time.sleep(5 * (tentative + 1))


def collecter_mois(session, station, debut, fin, dossier):
    nom = f"{station}_{debut:%Y-%m}"
    fichier = dossier / f"{nom}.json"
    fichier_provenance = dossier / f"{nom}_provenance.json"

    parametres = {
        "station_id": station,
        "nom_polluant": "no2,pm10",
        "date_debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date_fin": fin.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "temporalite": "horaire",
        "format": "json",
        "metadata": "true",
        "only_validate_values": "false",
    }

    
    if fichier.exists() and fichier_provenance.exists():
        provenance = json.loads(
            fichier_provenance.read_text(encoding="utf-8")
        )

        if provenance["parametres"] != parametres:
            raise ValueError(f"Paramètres incompatibles avec le cache : {nom}")

        contenu = json.loads(fichier.read_bytes())
        origine = "cache"

    else:
        time.sleep(2)

        reponse = telecharger_json(session, parametres)
        contenu = reponse.json()

        if not isinstance(contenu, dict):
            raise ValueError(f"{nom} : la réponse n’est pas un objet JSON.")

        if not isinstance(contenu.get("mesures"), list):
            raise ValueError(f"{nom} : liste 'mesures' absente.")

        temporaire = fichier.with_suffix(".json.part")
        temporaire.write_bytes(reponse.content)
        temporaire.replace(fichier)

        provenance = {
            "date_collecte_utc": datetime.now(timezone.utc).isoformat(),
            "url": reponse.url,
            "parametres": parametres,
            "code_http": reponse.status_code,
            "nombre_observations": len(contenu["mesures"]),
            "fichier_brut": fichier.name,
        }

        fichier_provenance.write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        origine = "API"
    if not isinstance(contenu, dict):
        raise ValueError(f"{nom} : format JSON inattendu.")

    if not isinstance(contenu.get("mesures"), list):
        raise ValueError(f"{nom} : liste 'mesures' absente.")

    nombre = len(contenu["mesures"])

    return {
        "id_station": station,
        "mois": debut.strftime("%Y-%m"),
        "debut_utc": debut.isoformat(),
        "fin_exclue_utc": fin.isoformat(),
        "nombre_lignes_brutes": nombre,
        "origine": origine,
        "statut": "ok" if nombre > 0 else "vide",
        "fichier": str(fichier),
        "erreur": "",
    }


def collecter_annee(stations, annee):

    if not stations:
        raise ValueError("La liste des stations est vide.")

    dossier = BRUTES / "pollution" / str(annee)
    dossier.mkdir(parents=True, exist_ok=True)

    # Treize bornes définissent les douze intervalles mensuels
    bornes = pd.date_range(
        start=f"{annee}-01-01",
        end=f"{annee + 1}-01-01",
        freq="MS",
        tz="UTC",
    )

    bilan = []

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": "ProjetEDA/1.0",
            "Accept": "application/json",
        })

        for station in stations:
            for debut, fin in zip(bornes[:-1], bornes[1:]):
                try:
                    resultat = collecter_mois(
                        session, station, debut, fin, dossier
                    )

                except (requests.RequestException, ValueError) as erreur:
                    # Une erreur de collecte n’est pas une absence de données
                    resultat = {
                        "id_station": station,
                        "mois": debut.strftime("%Y-%m"),
                        "debut_utc": debut.isoformat(),
                        "fin_exclue_utc": fin.isoformat(),
                        "nombre_lignes_brutes": None,
                        "origine": "",
                        "statut": "erreur",
                        "fichier": "",
                        "erreur": str(erreur),
                    }

                bilan.append(resultat)

                print(
                    station,
                    resultat["mois"],
                    resultat["statut"],
                    resultat["origine"],
                )

    return pd.DataFrame(bilan)

def recuperer_fichier(session, url, chemin):
    fichier_provenance = chemin.with_name(
        chemin.name + ".provenance.json"
    )
    if chemin.exists() and fichier_provenance.exists():
        provenance = json.loads(
            fichier_provenance.read_text(encoding="utf-8")
        )

        if provenance["url_demandee"] != url:
            raise ValueError(
                f"URL incompatible avec le fichier local : {chemin.name}"
            )

        print("Fichier local réutilisé :", chemin.name)
        return

    # Écrire dans un fichier temporaire
    temporaire = chemin.with_name(chemin.name + ".part")

    with session.get(url, stream=True, timeout=(15, 180)) as reponse:
        reponse.raise_for_status()

        # Télécharger par blocs pour limiter la mémoire utilisée
        with temporaire.open("wb") as sortie:
            for bloc in reponse.iter_content(chunk_size=1024 * 1024):
                if bloc:
                    sortie.write(bloc)

        provenance = {
            "url_demandee": url,
            "url_finale": reponse.url,
            "date_collecte_utc": datetime.now(timezone.utc).isoformat(),
            "code_http": reponse.status_code,
            "fichier": chemin.name,
            "taille_octets": temporaire.stat().st_size,
        }

    # Le fichier final n’est remplacé qu’après un téléchargement complet
    temporaire.replace(chemin)

    fichier_provenance.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Fichier téléchargé :", chemin.name)

def collecter_meteo(departement="13", annee=2025):
    #Récupérer les mesures horaires et le descriptif des variables

    url_catalogue = (
        "https://www.data.gouv.fr/api/1/datasets/"
        "donnees-climatologiques-de-base-horaires/"
    )

    dossier = BRUTES / "meteo"
    dossier.mkdir(parents=True, exist_ok=True)

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": "ProjetEDA/1.0"
        })

        #Récupérer le catalogue
        fichier_catalogue = dossier / "catalogue_horaire.json"
        recuperer_fichier(session, url_catalogue, fichier_catalogue)

        catalogue = json.loads(
            fichier_catalogue.read_text(encoding="utf-8")
        )

        # Chercher le fichier du département couvrant l’année étudiée
        motif = re.compile(
            rf"HOR_departement_{re.escape(departement)}"
            rf"_periode_(\d{{4}})-(\d{{4}})"
        )

        candidats = []

        for ressource in catalogue["resources"]:
            titre = ressource.get("title", "").strip()
            correspondance = motif.fullmatch(titre)

            if correspondance:
                premiere, derniere = map(int, correspondance.groups())

                if premiere <= annee <= derniere:
                    candidats.append(ressource)

        if len(candidats) != 1:
            raise ValueError(
                f"{len(candidats)} fichiers correspondent au département "
                f"{departement} et à l’année {annee}. Examiner le catalogue."
            )

        # Chercher le descriptif des variables météorologiques
        documentation = []

        for ressource in catalogue["resources"]:
            titre = ressource.get("title", "").strip()

            if titre == "H_descriptif_champs.csv":
                documentation.append(ressource)

        if len(documentation) != 1:
            raise ValueError("Descriptif des champs absent ou ambigu.")

        # Récupérer les mesures
        ressource = candidats[0]

        fichier_meteo = dossier / f"{ressource['title']}.csv.gz"
        fichier_documentation = dossier / "H_descriptif_champs.csv"

        recuperer_fichier(session, ressource["url"], fichier_meteo)
        recuperer_fichier(
            session,
            documentation[0]["url"],
            fichier_documentation,
        )

    return fichier_meteo, fichier_documentation

def collecter_incidents():
    url = "https://www.atmosud.org/incidents/historique"
    url_robots = "https://www.atmosud.org/robots.txt"
    agent = "ProjetEDA/1.0"

    dossier = BRUTES / "incidents"
    dossier.mkdir(parents=True, exist_ok=True)

    fichier_html = dossier / "historique_atmosud.html"
    fichier_provenance = dossier / "historique_provenance.json"

    # Réutiliser une collecte déjà documentée
    if fichier_html.exists() and fichier_provenance.exists():
        provenance = json.loads(
            fichier_provenance.read_text(encoding="utf-8")
        )
        if provenance["url_demandee"] != url:
            raise ValueError("La provenance ne correspond pas à la source.")

        html = fichier_html.read_bytes()

    else:
        with requests.Session() as session:
            session.headers.update({"User-Agent": agent})

            # Vérifier les indications du site avant la collecte
            robots = session.get(url_robots, timeout=(15, 60))
            robots.raise_for_status()

            regles = RobotFileParser()
            regles.parse(robots.text.splitlines())

            if not regles.can_fetch(agent, url):
                raise PermissionError(
                    "La collecte de cette page est interdite par robots.txt."
                )

            (dossier / "robots.txt").write_bytes(robots.content)

            time.sleep(2)

            reponse = session.get(url, timeout=(15, 60))
            reponse.raise_for_status()
            html = reponse.content

            temporaire = fichier_html.with_suffix(".html.part")
            temporaire.write_bytes(html)
            temporaire.replace(fichier_html)

            provenance = {
                "url_demandee": url,
                "url_finale": reponse.url,
                "date_collecte_utc": datetime.now(
                    timezone.utc
                ).isoformat(),
                "code_http": reponse.status_code,
                "fichier_brut": fichier_html.name,
            }

            fichier_provenance.write_text(
                json.dumps(provenance, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    # Analyse
    soup = BeautifulSoup(html, "html.parser")

    if soup.select_one(
        '.pager a[href], a[rel="next"], .pager__item--next a'
    ):
        raise ValueError(
            "Pagination détectée : compléter la collecte avant de poursuivre."
        )

    titres = soup.select(".card .field--name-title")

    if not titres:
        raise ValueError(
            "Aucun événement trouvé : vérifier la structure HTML."
        )

    lignes = []

    for titre in titres:
        carte = titre.find_parent(class_="card")

        dates = carte.select("time[datetime]")
        lien = carte.select_one('a[href^="/incidents/"]')
        territoires = carte.select_one(".card-body .semi-bold")

        if len(dates) != 2 or lien is None:
            raise ValueError(
                "Structure inattendue pour l’événement : "
                + titre.get_text(" ", strip=True)
            )

        lignes.append({
            "titre": titre.get_text(" ", strip=True),
            "territoires": (
                territoires.get_text(" ", strip=True)
                if territoires else None
            ),
            "debut_source": dates[0]["datetime"],
            "fin_source": dates[1]["datetime"],
            "url_evenement": urljoin(url, lien["href"]),
            "url_liste": url,
        })

    evenements = pd.DataFrame(lignes)

    # Contrôler les doublons
    if evenements["url_evenement"].duplicated().any():
        raise ValueError("Des événements sont présents plusieurs fois.")

    evenements["debut_utc"] = pd.to_datetime(
        evenements["debut_source"], utc=True, errors="raise"
    )
    evenements["fin_utc"] = pd.to_datetime(
        evenements["fin_source"], utc=True, errors="raise"
    )

    if (
        evenements[["debut_utc", "fin_utc"]].isna().any().any()
        or (evenements["fin_utc"] < evenements["debut_utc"]).any()
    ):
        raise ValueError("Dates d’événements manquantes ou incohérentes.")

    return evenements