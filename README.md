# Healthcare Dataset – Exploration et qualité des données

Projet d'analyse d'un jeu de données de séjours hospitaliers (55 500 lignes, 15 colonnes) :
profilage, détection d'anomalies (doublons, casse incohérente, valeurs aberrantes) en vue d'un nettoyage.

## Données

`data/healthcare_dataset.csv` : jeu de données **synthétique** (type Kaggle « Healthcare Dataset »),
ne contenant aucune donnée patient réelle. Colonnes : Name, Age, Gender, Blood Type, Medical Condition,
Date of Admission, Doctor, Hospital, Insurance Provider, Billing Amount, Room Number, Admission Type,
Discharge Date, Medication, Test Results.

> ⚠️ Ne jamais publier de vraies données de santé sur un dépôt public (RGPD / données sensibles). Ceci est un exercice.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

## Utilisation

```bash
python explore.py
```

Le script affiche : dimensions, types, valeurs manquantes, doublons, statistiques,
cohérence des noms (espaces, casse) et valeurs aberrantes (montants négatifs, sortie avant entrée).

## Constats de l'exploration

- 55 500 lignes, aucune valeur manquante
- 534 doublons exacts
- Noms en casse irrégulière (ex. `Bobby JacksOn`) : 55 467 enregistrements
- 108 montants de facturation négatifs
- Aucune sortie antérieure à l'admission

## Configuration (optionnel)

Copier `.env.example` en `.env` pour les paramètres de connexion MongoDB.

## Structure

```
.
├── data/
│   └── healthcare_dataset.csv
├── src/                 # code source du projet
├── tests/               # tests (pytest)
├── explore.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## Tests

```bash
pytest
```
