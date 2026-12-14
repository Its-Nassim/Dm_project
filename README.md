# HousePrice AI — ce prix est-il raisonnable ?

[![Tests](https://github.com/Its-Nassim/Dm_project/actions/workflows/tests.yml/badge.svg)](https://github.com/Its-Nassim/Dm_project/actions/workflows/tests.yml)

Mini-projet de fouille de données, EMP, 2026/2027.

L'application juge le **prix demandé** d'un logement du comté de King (État de Washington). Elle le
compare aux logements semblables et le range dans l'une de quatre classes : moins cher que la moyenne,
prix raisonnable, trop cher, beaucoup trop cher.

![Page de prédiction](docs/figures/app_prediction.png)

## Installation

**Python 3.12 au minimum** : numpy et scipy ne s'installent pas sur une version plus ancienne. Python 3.14 est
conseillé, car il a servi à entraîner le modèle. GitHub lance les tests sur ces deux versions.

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
| — *Pourquoi cet avis ?* | Effet de sept groupes de variables sur la réponse du modèle (valeurs de Shapley exactes) |
| — *Négocier* | Limite de prix raisonnable pour l'acheteur ou le vendeur, et cinq ventes comparables |
| **Carte** | Les 21 428 ventes à leur emplacement réel, ou les 70 codes postaux ; un clic ouvre l'analyse du logement |
| **Exploration** | Statistiques descriptives, données manquantes, distributions, fréquences, corrélations et filtres |
| **Modèles** | Comparaison des six familles et de la formule, matrice de confusion et courbes ROC de chaque modèle, comportement dans un quartier inconnu |
| **Jeu** | Dix logements de test à classer, contre le SVM et Zero-R |
| **À propos** | Méthode, limites et sources |

![Explication et négociation](docs/figures/app_conseil.png)

![Carte des ventes](docs/figures/app_carte.png)

![Jeu](docs/figures/app_jeu.png)

## Serveur et site web

Le modèle est aussi accessible par un serveur Flask ([`m5-backend/`](m5-backend)) et un site React
([`Frontend/`](Frontend)). Le serveur reçoit un logement ou un fichier CSV et répond avec la classe et les
probabilités. Les six modèles sont disponibles ; le SVM est utilisé par défaut.

Il faut Node.js 20.19 ou plus récent pour construire le site. Depuis la racine du dépôt, avec l'environnement
Python activé :

```bash
python m5-backend/scripts/export_models.py    # écrit les cinq autres modèles, quelques secondes
cd Frontend
npm ci
npm run build
cd ..
python m5-backend/app.py                      # site et serveur sur http://127.0.0.1:5000
```

Ne copiez pas `Frontend/.env.example` en `.env` : ce réglage remplace le modèle par des réponses simulées. Sans ce
fichier, les réponses viennent bien du modèle, même si le site affiche encore « Local mock response ».

Les routes, les formats et les erreurs sont décrits dans la [documentation de l'API](m5-backend/docs/API.md).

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

Le SVM dépasse chaque concurrent de façon significative (test de McNemar, p < 10⁻¹⁰⁰). Le détail par classe est
dans les [matrices de confusion](docs/figures/matrices_confusion.png) et les
[courbes ROC](docs/figures/courbes_roc.png) des six familles.

Six expériences complémentaires précisent ces résultats
([notebook](notebooks/experiences_complementaires.ipynb)) :

- **Comparaison avec la formule.** La classe se calcule aussi sans apprentissage automatique : prix au pied carré
  divisé par la médiane du quartier. Avec des médianes calculées sur l'apprentissage seulement, cette formule
  atteint 95,7 % d'exactitude, donc mieux que le SVM. Si l'on donne ce rapport aux modèles, un simple arbre
  atteint 95,9 % : il égale la formule, sans la dépasser.
- **Quartiers inconnus.** Sur des codes postaux absents de l'apprentissage, la formule n'a plus de médiane
  locale et son F1 macro tombe de 0,932 à 0,347. Le SVM tombe de 0,803 à 0,393. La forêt aléatoire (0,537) et
  l'arbre élagué (0,500) résistent mieux, sans être fiables pour autant.
- **Réglage du SVM.** Avec C = 1 000 au lieu de 100, l'exactitude sur le test passe de 85,2 % à 86,5 %.
  Le modèle exporté garde pour l'instant C = 100.
- **Cohérence avec le prix.** Pour 2 % des logements testés (20 sur 1 000), la classe prédite recule à un
  moment alors que le prix monte. L'application le signale.
- **Réglage de la forêt.** M4 n'avait testé que 8 réglages. Avec 40 tirages et une grille ciblée, la forêt passe
  de 64,3 % à 69,9 % d'exactitude sur le test, et de 0,586 à 0,656 de F1 macro. Elle prend de peu la deuxième
  place à l'arbre, loin derrière le SVM ([figure](docs/figures/foret_recherche_elargie.png)).
- **Fiabilité des probabilités.** Quand le SVM annonce plus de 90 %, il a raison dans 96,5 % des cas dans un
  quartier connu, mais dans 43 % des cas seulement dans un quartier inconnu
  ([figure](docs/figures/fiabilite_probabilites.png)). L'application avertit donc quand le code postal est
  inconnu.

![F1 macro des modèles, comparé à la formule](docs/figures/formule_et_modeles.png)

Des tests statistiques portent aussi sur la classe de prix
([notebook](notebooks/tests_statistiques_cible.ipynb)). Ils utilisent les onze variables qui n'entrent pas dans
la règle, avec une correction des tests multiples (Holm et Benjamini-Hochberg) :

- **Liens faibles.** Les onze variables sont liées à la classe, mais l'effet est faible ou négligeable. La
  comparaison au quartier et à la taille retire donc l'essentiel.
- **Une exception.** Au bord de l'eau, 85 % des logements sont « beaucoup trop chers », contre 6 % des autres
  (khi-deux, V de Cramér = 0,28).
- **Rénovation.** Un logement rénové est plus souvent jugé trop cher dans 18 codes postaux sur 56. Il en reste
  7 après la correction de Benjamini-Hochberg.

Les explications et les conseils ont aussi été contrôlés sur 300 logements de test :

- **Explications.** Le prix, la surface et le quartier portent 95 % des effets. Ce sont les variables qui
  définissent la classe : le modèle a bien retrouvé la règle.
- **Limite de prix.** Celle du modèle et celle de la règle diffèrent de 4 % en médiane. Elles sont à moins de
  10 % l'une de l'autre pour 85 % des logements. L'application garde la plus basse.

## Limites

- La classe est calculée à partir du prix, de la surface et du code postal, qui sont aussi des entrées du
  modèle. Le score mesure donc la capacité à retrouver cette règle, pas la vraie valeur d'un bien. Dans un
  quartier connu, la formule seule est plus exacte que le SVM.
- La règle ignore la qualité du logement : au bord de l'eau, 85 % des logements sont classés « beaucoup
  trop cher ».
- Les ventes datent de mai 2014 à mai 2015, dans un seul comté.

## Équipe

| Code | Compte GitHub | Rôle | Dossier |
|---|---|---|---|
| RSD01 | [alibayarassou](https://github.com/alibayarassou) | M1 — données et analyse exploratoire | [`Data_Cleaning/`](Data_Cleaning) |
| IASD18 | [mezhoudkarim08-create](https://github.com/mezhoudkarim08-create) | M2 — création de la cible | [`Target_creation/`](Target_creation) |
| IASD10 (leader) | [Its-Nassim](https://github.com/Its-Nassim) | M3 — prétraitement et évaluation | [`m3-preprocessing/`](m3-preprocessing) |
| RSD15 | [pavixo](https://github.com/pavixo) | M4 — modélisation et comparaison ; application Streamlit et expériences complémentaires | [`m4-decision-tree/`](m4-decision-tree), [`src/`](src), [`experiments/`](experiments) |
| CS11 | [anrayen](https://github.com/anrayen) | M5 — serveur Flask | [`m5-backend/`](m5-backend) |
| IASD20 | [Oukrif1001](https://github.com/Oukrif1001) | M6 — interface web React | [`Frontend/`](Frontend) |

Une partie des commits personnels se trouve dans les branches des modules :
[`m2-target-creation`](https://github.com/Its-Nassim/Dm_project/commits/m2-target-creation),
[`m3-preprocessing`](https://github.com/Its-Nassim/Dm_project/commits/m3-preprocessing),
[`m5-backend`](https://github.com/Its-Nassim/Dm_project/commits/m5-backend),
[`m6-frontend`](https://github.com/Its-Nassim/Dm_project/commits/m6-frontend) et
[`Merging-Branch`](https://github.com/Its-Nassim/Dm_project/commits/Merging-Branch).

## Organisation du dépôt

```
data/            table des prix médians utilisée par l'application, index des jeux de données
notebooks/       expériences complémentaires, tests statistiques, index des notebooks des modules
src/             application Streamlit (app.py) et paquet housing
docs/            rapport PDF et figures
experiments/     scripts des expériences complémentaires et leurs résultats
scripts/         génération de data/peer_reference.csv
tests/           tests de l'application
Data_Cleaning/  Target_creation/  m3-preprocessing/  m4-decision-tree/  m5-backend/  Frontend/   modules M1 à M6
```

## Reproduire

```bash
python -m pytest                              # tests de l'application
python -m pytest m5-backend/tests             # tests du serveur Flask
python scripts/build_peer_reference.py        # table des prix médians
python experiments/grouped_zipcode_cv.py      # quartiers inconnus
python experiments/svm_extended_grid.py       # grille étendue du SVM, une dizaine de minutes
python experiments/price_monotonicity.py      # cohérence avec le prix, quelques minutes
python experiments/rule_baseline.py           # modèles comparés à la formule, environ cinq minutes
python experiments/forest_extended_search.py  # recherche élargie de la forêt, une vingtaine de minutes
python experiments/probability_reliability.py # fiabilité des probabilités du SVM, quelques minutes
python experiments/roc_all_models.py          # courbes ROC des six familles, moins d'une minute
python experiments/advice_summary.py          # contrôle des explications et des limites de prix
python experiments/target_tests.py            # tests statistiques sur la classe de prix
python experiments/plot_results.py            # figures des expériences dans docs/figures/
```

GitHub lance ces deux séries de tests, et celle du module M4, à chaque pull request et à chaque envoi sur `main`.

L'entraînement des six modèles est décrit dans [`m4-decision-tree/README.md`](m4-decision-tree/README.md).

## Documentation

- [Rapport du mini-projet](docs/Rapport_MiniProject.pdf)
- [Fiche du modèle](m4-decision-tree/docs/model_card.md)
- [Documentation de l'API](m5-backend/docs/API.md)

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
