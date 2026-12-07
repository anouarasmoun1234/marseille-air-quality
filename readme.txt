VENTS DE MISTRAL ET QUALITÉ DE L’AIR À MARSEILLE
1. OBJECTIF

Étudier les associations entre le vent et les concentrations de NO2 et de PM10 dans cinq stations de Marseille pendant l’année 2025.

2. STRUCTURE DU PROJET

PROJET_EDA.ipynb : exécution du projet, résultats et interprétations.

src/
- config.py : chemins des dossiers et paramètres du projet.
- collecte.py : collecte des données et sauvegarde des sources brutes.
- preparation.py : nettoyage, intégration et création des variables.
- analyse.py : statistiques, corrélations, comparaison des régimes et ACP.
- visualisation.py : création et sauvegarde des figures.

data/
- brutes/ : fichiers téléchargés et informations de provenance.
- intermediaires/ : données issues des étapes intermédiaires.
resultats/
- tableaux/ : résultats exportés en CSV.
- figures/ : graphiques produits.
VENTS DE MISTRAL ET QUALITÉ DE L’AIR À MARSEILLE
Anouar ASMOUN — M2 SID — Fouille de données — 2026–2027

1. OBJECTIF

Étudier les associations entre le vent et les concentrations de NO2
et de PM10 dans cinq stations de Marseille pendant l’année 2025.

L’étude est exploratoire : une corrélation ne démontre pas
une relation causale.


2. STRUCTURE DU PROJET

PROJET_EDA.ipynb : exécution du projet, résultats et interprétations.

src/
- config.py : chemins des dossiers et paramètres du projet.
- collecte.py : collecte des données et sauvegarde des sources brutes.
- preparation.py : nettoyage, intégration et création des variables.
- analyse.py : statistiques, corrélations, comparaison des régimes et ACP.
- visualisation.py : création et sauvegarde des figures.
- __init__.py : identification du package Python.

data/
- brutes/ : fichiers téléchargés et informations de provenance.
- intermediaires/ : données issues des étapes intermédiaires.
- preparees/ : données préparées pour l’analyse.

resultats/
- tableaux/ : résultats exportés en CSV.
- figures/ : graphiques produits.


3. INSTALLATION

Bibliothèques nécessaires :

pip install requests beautifulsoup4 pandas numpy matplotlib seaborn scikit-learn scipy jupyter ipykernel


4. EXÉCUTION
- Ouvrir PROJET_EDA.ipynb.
- Redémarrer le noyau et exécuter toutes les cellules dans l’ordre.

5. SOURCES DES DONNÉES

- AtmoSud : API des stations et des mesures horaires de pollution.
- Météo-France via data.gouv.fr : fichiers des observations horaires.
- AtmoSud : extraction HTML des événements avec BeautifulSoup.

6. DONNÉES ET RÉSULTATS

Les fonctions de collecte réutilisent les fichiers locaux lorsque
le cache et sa provenance sont disponibles et compatibles.
L’inventaire des stations AtmoSud est interrogé à chaque exécution.

