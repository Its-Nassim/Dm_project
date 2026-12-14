# Données

Chaque module garde ses propres fichiers. Ce dossier contient la table ajoutée pour les compléments et
indique où trouver le reste.

| Étape | Fichier | Lignes |
|---|---|---:|
| Données brutes | [`Data_Cleaning/data/raw/usa_house_data.csv`](../Data_Cleaning/data/raw/usa_house_data.csv) | 21 613 |
| Données nettoyées (M1) | [`Data_Cleaning/data/processed/house_clean.csv`](../Data_Cleaning/data/processed/house_clean.csv) | 21 428 |
| Données étiquetées (M2) | [`Target_creation/data/labeled/house_labeled.csv`](../Target_creation/data/labeled/house_labeled.csv) | 21 428 |
| Partition 80/20 (M3) | [`m3-preprocessing/data/split/`](../m3-preprocessing/data/split) | 17 142 + 4 286 |
| Prix médians par groupe | [`peer_reference.csv`](peer_reference.csv) | 210 |

## `peer_reference.csv`

Une ligne par code postal et par tranche de surface. Généré par `python scripts/build_peer_reference.py` à
partir des fichiers de M2.

| Colonne | Signification |
|---|---|
| `zipcode` | code postal, à lire comme du texte |
| `size_bucket` | tranche de surface habitable : 0, 1 ou 2 |
| `sqft_min`, `sqft_max` | bornes de la tranche, en pieds carrés |
| `n_houses` | nombre de logements du groupe |
| `peer_level` | `fine` : médiane du groupe ; `coarse` : médiane du code postal (moins de 30 logements) |
| `peer_median` | prix médian au pied carré, en dollars |

Source d'origine : *House Sales in King County, USA* (Kaggle, `harlfoxem/housesalesprediction`).
