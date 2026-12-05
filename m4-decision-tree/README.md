# M4 — Benchmark des six algorithmes et analyse du Decision Tree

Travail du membre 4 (`pavixo`) : mise en œuvre des **six familles
d'algorithmes** exigées par le cahier des charges, optimisation par validation
croisée stratifiée 5 plis, analyse approfondie du Decision Tree, comparaison
statistique, ablations et export du modèle déployé.

| Famille | Implémentation |
|---|---|
| Zero-R | `DummyClassifier(strategy="most_frequent")` |
| K-NN | `KNeighborsClassifier` + StandardScaler |
| Decision Tree | `DecisionTreeClassifier` + élagage `ccp_alpha` |
| Random Forest | `RandomForestClassifier` |
| Naive Bayes | `GaussianNB` (+ `MultinomialNB` en annexe) |
| SVM | `SVC` RBF + StandardScaler |

## Résultats clés

| Modèle | Accuracy | F1 macro | ROC-AUC | F1 macro CV (5 plis) |
|---|---:|---:|---:|---:|
| Zero-R | 0.586 | 0.185 | 0.500 | 0.185 ± 0.000 |
| KNN | 0.622 | 0.480 | 0.748 | 0.480 ± 0.011 |
| Decision Tree | 0.683 | 0.600 | 0.799 | 0.584 ± 0.011 |
| Random Forest | 0.643 | 0.586 | 0.865 | 0.586 ± 0.008 |
| GaussianNB | 0.598 | 0.345 | 0.709 | 0.331 ± 0.012 |
| SVM | 0.852 | 0.810 | 0.968 | 0.803 ± 0.008 |

Le **SVM** est retenu pour le déploiement : meilleur F1
macro en validation croisée (0.8030 ±
0.0075) et sur le test
(0.8095), avec un ROC-AUC de
0.9681 et un QWK de
0.8659. Latence d'inférence du modèle : 28.3 ms par prédiction (hors serveur).

Le **Decision Tree** reste le modèle d'interprétation. L'élagage par
coût-complexité réduit l'arbre de 3 734 à 1130 feuilles (profondeur
30) et améliore le F1 macro de validation (0,574 →
0.5839). Sur des **zipcodes jamais vus**, le F1 tombe à
0.3757 : c'est la borne réaliste de généralisation.

## Rapport

Le rapport complet du module est dans
[`docs/Rapport_M4.pdf`](docs/Rapport_M4.pdf) (source Markdown :
[`docs/Rapport_M4.md`](docs/Rapport_M4.md)). Il couvre le protocole, les
résultats par défaut et tunés, l'analyse du Decision Tree, les tests
statistiques, les ablations et la fiche du modèle.

## Installation

Depuis le dossier `m4-decision-tree/` :

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Versions verrouillées : `scikit-learn==1.9.1`, `pandas==3.0.6`,
`numpy==2.5.5`. Un modèle joblib n'est pas garanti compatible entre versions
majeures de scikit-learn.

## Reproduire

Depuis la racine du dépôt :

```bash
python m4-decision-tree/scripts/run_experiments.py --stage default
python m4-decision-tree/scripts/run_experiments.py --stage dt
python m4-decision-tree/scripts/run_experiments.py --stage tune
python m4-decision-tree/scripts/run_experiments.py --stage svm
python m4-decision-tree/scripts/run_experiments.py --stage final
python m4-decision-tree/scripts/run_experiments.py --stage extras
```

Chaque étape écrit ses tableaux dans `results/`, ses figures dans
`docs/figures/` et, pour la dernière, le pipeline dans
`model/house_model.joblib`.

## Notebook

`notebook/M4_decision_tree.ipynb` est le rapport exécutable : il recharge les
artefacts et s'exécute de haut en bas sans réentraîner les modèles lourds.
`notebook/M4_load_test.ipynb` teste l'artefact exporté (une ligne, un lot, un
zipcode inconnu, un prix invalide).

## Tests

```bash
python -m pytest m4-decision-tree/tests -q
```

Les tests couvrent le contrat des features (aucune colonne de fuite), le
chargement du modèle dans un processus neuf, `predict_proba`, un zipcode
inconnu et un prix invalide.

## Contrat d'interface (pour M5/M6)

Ce contrat décrit ce que M4 fournit ; l'application et l'interface sont hors
périmètre de ce dossier.

| Élément | Valeur |
|---|---|
| Modèle | `model/house_model.joblib` |
| Métadonnées | `model/model_metadata.json` |
| Schéma | `../m3-preprocessing/model/feature_schema.json` |
| Entrée | 15 colonnes, `price > 0`, `zipcode` en texte |
| Sortie | `class_id` 0–3, `class_name`, 4 probabilités |
| Chargement | une seule fois au premier appel |

Le modèle doit être chargé **une seule fois** au premier appel du serveur,
jamais réentraîné dans l'application.

## Structure

```text
m4-decision-tree/
├── README.md
├── requirements.txt
├── notebook/
│   ├── M4_decision_tree.ipynb
│   └── M4_load_test.ipynb
├── scripts/run_experiments.py
├── scripts/build_report.py
├── src/m4_core.py
├── tests/
├── docs/
│   ├── benchmark_protocol.md
│   ├── model_card.md
│   ├── Rapport_M4.md
│   ├── Rapport_M4.pdf
│   ├── report/M4_report_section.md
│   ├── figures/
│   └── tables/
├── results/
└── model/
    ├── house_model.joblib
    └── model_metadata.json
```

## Décisions de conception

- **Six familles** dans le tableau principal ; `MultinomialNB` reste en annexe
  (variables continues, hypothèse inadaptée).
- `price` reste une feature : c'est le prix que l'application évalue.
- Les colonnes de construction de la cible (`price_per_sqft`, `size_bucket`,
  `peer_median`, `peer_level`, `ratio`) sont interdites et testées.
- Métrique principale : **F1 macro**, à cause du déséquilibre (classe 3 =
  6,4 %).
- Le test set n'est utilisé qu'une fois, après sélection par validation
  croisée.
