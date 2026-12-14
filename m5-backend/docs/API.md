# API du serveur Flask (M5)

Serveur : `python m5-backend/app.py` → <http://127.0.0.1:5000>. Les réponses sont en JSON, sauf le fichier
de résultats (`text/csv`). Les noms de colonnes sont ceux de `m3-preprocessing/model/feature_schema.json`.

Six modèles sont chargés **une seule fois** au démarrage : `zero_r`, `knn`, `decision_tree`, `random_forest`,
`naive_bayes`, `svm` (modèle par défaut, celui que M4 a déployé). Le modèle se choisit avec le paramètre
`?model=<clé>` (ou, pour `/predict`, avec la clé `"model"` du corps JSON).

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/` | Page principale (build React de `Frontend/dist`), sinon description JSON de l'API |
| GET | `/health` | Le serveur tourne-t-il, combien de modèles sont chargés |
| GET | `/schema` | Contenu de `feature_schema.json` (colonnes, plages, codes postaux, libellés) |
| GET | `/models` | Les six modèles : disponibilité et métriques de test |
| GET | `/model_info[?model=]` | Détail d'un modèle : métriques, paramètres, importance des variables |
| POST | `/predict[?model=]` | Une maison (JSON) |
| POST | `/predict_all` | Une maison classée par tous les modèles disponibles |
| POST | `/predict_batch[?model=]` | Fichier CSV (`multipart/form-data`, champ `file`) |
| GET | `/download/<fichier>` | Fichier CSV de résultats produit par `/predict_batch` |

## Entrée d'une maison

Les 15 colonnes du modèle, **le prix demandé compris** (`price`, en USD). Les surfaces sont en pieds carrés.

| Champ | Règle |
|---|---|
| `price` | obligatoire, nombre strictement positif (USD) |
| `zipcode` | obligatoire, code postal à 5 chiffres (`98115`, `"98115"`) ; un code inconnu du modèle donne un avertissement |
| `waterfront`, `renovated` | 0 ou 1 |
| `bedrooms`, `view`, `condition`, `grade`, `sqft_*`, `yr_built` | nombres entiers positifs ou nuls |
| `bathrooms`, `floors` | nombres positifs ou nuls (décimaux permis : 2.25, 1.5) |
| autres champs numériques | vide accepté : remplacé par la médiane de l'apprentissage, avec un avertissement |

- Le formulaire du site envoie `yr_renovated` (année) : `renovated` en est déduit (`yr_renovated != 0`, règle de M1).
- Les champs inconnus (`id`, `date`, `lat`, `long`, `sqft_living15`, `sqft_lot15`…) sont ignorés et listés dans
  `ignored_fields`.
- Une valeur hors de la plage apprise est acceptée avec un avertissement (`warnings`).

## `POST /predict`

```bash
curl -X POST http://127.0.0.1:5000/predict -H "Content-Type: application/json" -d '{
  "price": 450000, "bedrooms": 3, "bathrooms": 2.5, "sqft_living": 1900, "sqft_lot": 7000,
  "floors": 2, "waterfront": 0, "view": 0, "condition": 3, "grade": 7, "sqft_above": 1900,
  "sqft_basement": 0, "yr_built": 1990, "zipcode": "98115", "renovated": 0}'
```

```json
{
  "model": "svm",
  "model_name": "Support Vector Machine (RBF)",
  "class_id": 0,
  "class_name": "Cheaper than average",
  "probabilities": {"0": 0.9976, "1": 0.0024, "2": 0.0, "3": 0.0},
  "warnings": [],
  "ignored_fields": [],
  "latency_ms": 26.1
}
```

Classes : `0` Cheaper than average · `1` Reasonable price · `2` Over priced · `3` Too over priced.

## `POST /predict_all`

Même entrée que `/predict`. Réponse : `results` (un objet `class_id`, `class_name`, `probabilities` par modèle
disponible), `unavailable` (modèles dont le fichier manque), `majority_class_id`, `majority_class_name`,
`all_agree`, `warnings`, `ignored_fields`.

## `POST /predict_batch`

```bash
curl -F file=@m5-backend/sample_data/sample_houses.csv "http://127.0.0.1:5000/predict_batch?model=random_forest"
```

Le CSV a une ligne d'en-tête ; le séparateur `,` ou `;` est reconnu ; l'encodage est UTF-8. Les colonnes en trop
sont conservées dans le fichier de résultats mais ignorées par le modèle. Limites : 5 Mo et 5 000 lignes
(`MAX_UPLOAD_MB`, `MAX_ROWS`).

Une ligne invalide est signalée sans bloquer les autres.

```json
{
  "model": "svm",
  "summary": {"rows": 6, "predicted": 3, "failed": 3,
              "class_counts": {"Cheaper than average": 2, "Reasonable price": 1, "Over priced": 0, "Too over priced": 0}},
  "rows": [
    {"row": 1, "price": 234950.0, "class_id": 1, "class_name": "Reasonable price",
     "probabilities": {"0": 0.5516, "1": 0.4478, "2": 0.0004, "3": 0.0002}},
    {"row": 2, "price": 0.0, "error": "price: must be greater than 0"}
  ],
  "ignored_columns": ["listing_id"],
  "download_url": "/download/results_87a65c66e0dd.csv"
}
```

Le fichier téléchargé reprend le CSV envoyé et ajoute `predicted_class`, `predicted_label`, `proba_0`…`proba_3`,
`warnings` et `error`. Il est supprimé du serveur après une heure (`RESULT_TTL_SECONDS`).

## Erreurs

Toutes les erreurs sont du JSON `{"error": "<message>", ...}`.

| Code | Cas | Champs supplémentaires |
|---|---|---|
| 400 | corps non JSON, JSON invalide, ce n'est pas un objet | |
| 400 | valeur invalide ou champ manquant | `fields` (colonne → problème), `expected_fields` |
| 400 | modèle inconnu | `valid_models` |
| 400 | CSV : aucun fichier, fichier vide, sans ligne, non UTF-8, trop de lignes | `max_rows` |
| 400 | CSV : colonne obligatoire absente | `fields`, `expected_columns`, `found_columns` |
| 404 | route ou fichier de résultats inconnu ou expiré ; `/model_info` sans aucun modèle | |
| 405 | méthode non permise | |
| 413 | fichier de plus de 5 Mo | |
| 500 | erreur interne (détail dans les journaux, jamais dans la réponse) | |
| 503 | modèle connu mais fichier absent ou illisible | `available_models` |

```json
{"error": "price: must be greater than 0; zipcode: must be a 5-digit zip code (got '12')",
 "fields": {"price": "must be greater than 0", "zipcode": "must be a 5-digit zip code (got '12')"},
 "expected_fields": ["price", "bedrooms", "...", "renovated"]}
```

## Configuration

Variables d'environnement facultatives (valeurs par défaut dans `house_api/config.py`) : `PORT`, `HOST`,
`DEFAULT_MODEL`, `MODELS_DIR`, `MAX_UPLOAD_MB`, `MAX_ROWS`, `RESULT_TTL_SECONDS`, `CORS_ORIGINS`, `LOG_LEVEL`,
`LOG_FILE`, `FRONTEND_DIST`.
