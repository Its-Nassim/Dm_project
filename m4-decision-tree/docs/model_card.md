# Model card — SVM

## Identification

| Champ | Valeur |
|---|---|
| Nom | `house_model.joblib` |
| Type | Pipeline scikit-learn (`ColumnTransformer` + `SVM`) |
| Version | 1.0 |
| Date d'entraînement | 2026-12-04 |
| Auteur | M4 — pavixo |
| Version scikit-learn | 1.9.1 |
| Taille | 5.81 Mo |
| Licence | Usage pédagogique |

## Usage prévu

Estimer si le prix demandé pour un logement du **comté de King
(Washington)** est :

- 0 — nettement moins cher que ses pairs ;
- 1 — raisonnable ;
- 2 — trop cher ;
- 3 — beaucoup trop cher.

L'application Flask (`src/app.py`) expose ce modèle derrière `/api/predict`
et `/predict`. Le modèle est chargé une fois au premier appel, jamais réentraîné
en production.

## Hors périmètre

- Logements hors du comté de King.
- Estimation de la valeur de marché : le modèle juge un **prix demandé**, il
  ne prédit pas un prix.
- Décision d'octroi de crédit, de fiscalité ou d'assurance.
- Biens exceptionnels (bord de mer, vue panoramique) : les groupes de
  comparaison de M2 ne tiennent pas compte de ces attributs, le modèle a
  tendance à les classer « trop chers ».

## Données d'entraînement

| Élément | Valeur |
|---|---|
| Source | Kaggle — House Sales in King County |
| Lignes d'entraînement | 17 142 |
| Lignes de test | 4 286 |
| Features | 15 (`price` inclus) |
| Cible | `price_category` (4 classes) |
| Colonnes exclues | `price_per_sqft`, `size_bucket`, `peer_median`, `peer_level`, `ratio` |

## Performances

| Métrique | Valeur |
|---|---:|
| Accuracy (test) | 0.8521 |
| F1 macro (test) | 0.8095 |
| ROC-AUC OvR macro (test) | 0.9681 |
| QWK (test) | 0.8659 |
| F1 macro (CV 5 plis) | 0.8030 |
| F1 macro sur zipcodes inconnus | 0.3757 |

Les métriques par classe sont dans `results/final_per_class.csv`, les
prédictions de test dans `results/test_predictions.csv`.

## Hyperparamètres

```json
{
  "clf__C": 100,
  "clf__cache_size": 2000,
  "clf__class_weight": null,
  "clf__gamma": 0.01,
  "clf__kernel": "rbf"
}
```

## Entrées

15 colonnes, dans l'ordre de `m3-preprocessing/model/feature_schema.json` :

```text
price, bedrooms, bathrooms, sqft_living, sqft_lot, floors, waterfront, view,
condition, grade, sqft_above, sqft_basement, yr_built, zipcode, renovated
```

Règles :

- `price` obligatoire, numérique, strictement positif ;
- `zipcode` obligatoire, texte (les valeurs `98115.0` sont normalisées) ;
- les autres numériques peuvent être absentes (imputation médiane) ;
- un zipcode inconnu est accepté (one-hot ignoré).

## Sorties

```json
{
  "class_id": 1,
  "class_name": "Reasonable price",
  "probabilities": {
    "Cheaper than average": 0.08,
    "Reasonable price": 0.71,
    "Over priced": 0.18,
    "Too over priced": 0.03
  }
}
```

Les probabilités somment à 1. Pour le SVM, elles sont calibrées par Platt
(`probability=True`) ; le log-loss correspondant est dans
`results/final_metrics.csv`.

## Latence et ressources

| Mesure | Valeur |
|---|---|
| Chargement initial | ~1 s |
| Prédiction + probabilités (1 ligne) | 28.3 ms (médiane) |
| Taille du fichier | 5.81 Mo |
| Dépendances | scikit-learn, pandas, numpy, joblib |

## Limites et biais

- La cible est construite à partir de `price`, `sqft_living` et `zipcode` :
  le modèle apprend en partie la règle de M2.
- Le split aléatoire mélange les zipcodes ; sur des quartiers inconnus, le F1
  chute à 0.3757.
- La classe 3 est minoritaire (6,4 %) et moins bien rappelée.
- Les attributs de qualité (vue, bord de mer, grade) ne sont pas dans les
  groupes de comparaison de la cible.
- Le modèle n'a pas été audité pour l'équité entre quartiers.

## Vérifications

```bash
python -m pytest m4-decision-tree/tests -q
python -m pytest tests/test_app.py -q
python m4-decision-tree/scripts/run_experiments.py --stage final
```

Les tests vérifient le chargement, `predict`, `predict_proba`, un lot, un
zipcode inconnu, un prix invalide et la monotonie du prix.

## Maintenance

- Réentraîner si la distribution des prix ou des zipcodes change.
- Conserver la même version de scikit-learn que celle du fichier
  `requirements.txt` : un modèle joblib n'est pas garanti compatible entre
  versions majeures.
- Mettre à jour `model_metadata.json` et ce document à chaque réentraînement.
