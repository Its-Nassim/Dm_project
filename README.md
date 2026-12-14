# HousePrice AI — ce prix est-il raisonnable ?

Mini-projet de fouille de données, EMP, 2026/2027.

L'application juge le **prix demandé** d'un logement du comté de King (État de Washington). Elle le
compare aux logements semblables et le range dans l'une de quatre classes : moins cher que la moyenne,
prix raisonnable, trop cher, beaucoup trop cher.

![Page de prédiction](docs/figures/app_prediction.png)

## Installation

Python 3.14 est conseillé : c'est la version qui a servi à entraîner le modèle.

```bash
git clone https://github.com/Its-Nassim/Dm_project.git
cd Dm_project
python -m venv .venv
.venv\Scripts\activate          # Windows ; sous Linux ou macOS : source .venv/bin/activate
pip install -r requirements.txt
streamlit run src/app.py
```

L'application s'ouvre sur <http://localhost:8501>. Le modèle et les données sont déjà dans le dépôt :
aucun entraînement n'est nécessaire.

## Ce que fait l'application

| Page | Contenu |
|---|---|
| **Prédiction** | Classe et probabilités mises à jour à chaque saisie, comparaison aux logements semblables, effet d'un changement de prix, traitement d'un fichier CSV |
| **Exploration** | Statistiques descriptives, données manquantes, distributions, fréquences, corrélations et filtres |
| **Modèles** | Comparaison des six familles, matrices de confusion, courbes ROC, comportement dans un quartier inconnu |
| **À propos** | Méthode, limites et sources |

## Résultats clés

Jeu de test : 4 286 logements jamais vus pendant l'apprentissage.

| Modèle | Exactitude | F1 macro | ROC-AUC | QWK |
|---|---:|---:|---:|---:|
| **SVM (RBF), retenu** | **0,852** | **0,810** | **0,968** | **0,866** |
| Arbre de décision élagué | 0,683 | 0,600 | 0,799 | 0,656 |
| Forêt aléatoire | 0,643 | 0,586 | 0,865 | 0,649 |
| K-NN | 0,622 | 0,480 | 0,748 | 0,470 |
| Bayes gaussien | 0,598 | 0,345 | 0,709 | 0,275 |
| Zero-R (référence) | 0,586 | 0,185 | 0,500 | 0,000 |

Le SVM dépasse chaque concurrent de façon significative (test de McNemar, p < 10⁻¹⁰⁰).

Trois expériences complémentaires précisent ces résultats
([notebook](notebooks/experiences_complementaires.ipynb)) :

- **Quartiers inconnus.** Sur des codes postaux absents de l'apprentissage, le F1 macro du SVM tombe de
  0,803 à 0,393. L'arbre élagué résiste mieux (0,500).
- **Réglage du SVM.** Avec C = 1 000 au lieu de 100, l'exactitude sur le test passe de 85,2 % à 86,5 %.
  Le modèle exporté garde pour l'instant C = 100.
- **Cohérence avec le prix.** Pour 2 % des logements testés (20 sur 1 000), la classe prédite recule à un
  moment alors que le prix monte. L'application le signale.

## Limites

- La classe est calculée à partir du prix, de la surface et du code postal, qui sont aussi des entrées du
  modèle. Le score mesure donc la capacité à retrouver cette règle, pas la vraie valeur d'un bien.
- La règle ignore la qualité du logement : au bord de l'eau, 85 % des logements sont classés « beaucoup
  trop cher ».
- Les ventes datent de mai 2014 à mai 2015, dans un seul comté.

## Équipe

| Code | Rôle | Dossier |
|---|---|---|
| RSD01 | M1 — données et analyse exploratoire | [`Data_Cleaning/`](Data_Cleaning) |
| IASD18 | M2 — création de la cible | [`Target_creation/`](Target_creation) |
| IASD10 (leader) | M3 — prétraitement et évaluation | [`m3-preprocessing/`](m3-preprocessing) |
| RSD15 | M4 — modélisation et comparaison ; application Streamlit et expériences complémentaires | [`m4-decision-tree/`](m4-decision-tree), [`src/`](src), [`experiments/`](experiments) |
| CS11 | M5 — serveur Flask | branche [`m5-backend`](https://github.com/Its-Nassim/Dm_project/tree/m5-backend) |
| IASD20 | M6 — interface web React | [`Frontend/`](Frontend) |

## Organisation du dépôt

```
data/            table des prix médians utilisée par l'application, index des jeux de données
notebooks/       expériences complémentaires, index des notebooks des modules
src/             application Streamlit (app.py) et paquet housing
docs/            rapport PDF et figures
experiments/     scripts des expériences complémentaires et leurs résultats
scripts/         génération de data/peer_reference.csv
tests/           tests de l'application
Data_Cleaning/  Target_creation/  m3-preprocessing/  m4-decision-tree/  Frontend/   modules M1 à M4 et M6
```

## Reproduire

```bash
python -m pytest                              # tests de l'application
python scripts/build_peer_reference.py        # table des prix médians
python experiments/grouped_zipcode_cv.py      # quartiers inconnus
python experiments/svm_extended_grid.py       # grille étendue du SVM, une dizaine de minutes
python experiments/price_monotonicity.py      # cohérence avec le prix, quelques minutes
python experiments/plot_results.py            # figures de docs/figures/
```

L'entraînement des six modèles est décrit dans [`m4-decision-tree/README.md`](m4-decision-tree/README.md).

## Documentation

- [Rapport du mini-projet](docs/Rapport_MiniProject.pdf)
- [Fiche du modèle](m4-decision-tree/docs/model_card.md)

## Utilisation de l'IA

L'application Streamlit, les expériences complémentaires, leurs tests, ce README et le rapport ont été réalisés
avec l'aide de Claude (Claude Code).

Outils déclarés par l'équipe pour les modules :

| Module | Outil |
|---|---|
| M1 | ChatGPT |
| M2 | Claude |
| M3 | Claude |
| M4 | Claude |
| M5 | ChatGPT |
| M6 | Claude ; l'historique git indique aussi GitHub Copilot et Devin comme coauteurs de certains commits |

Aucun modèle de langage n'intervient dans les prédictions.
