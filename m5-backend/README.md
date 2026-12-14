# M5 — Serveur Flask

Travail du membre 5 : le serveur qui charge les modèles entraînés par M4 et sert les prédictions au site web
de M6. Il s'appuie sur le prototype de la branche `m5-backend` (`app.py` et `backend_tools.py`), repris et
complété.

```
Navigateur ──HTTP──▶ Flask (house_api) ──DataFrame validé──▶ Pipeline joblib ──▶ classe + probabilités ──▶ JSON / CSV
```

## Ce que fait le serveur

- **Six modèles** (Zero-R, K-NN, arbre de décision, forêt aléatoire, Bayes naïf, SVM), chargés **une seule fois**
  au démarrage. Le SVM est le modèle par défaut ; `?model=<clé>` choisit un autre modèle.
- **Contrat lu dans `feature_schema.json`** : noms et ordre des colonnes, plages, codes postaux, libellés.
  Aucune liste de colonnes n'est recopiée dans le code.
- **Validation** : prix obligatoire et strictement positif, types, plages, colonnes manquantes ; toutes les erreurs
  d'une maison sont renvoyées en une fois, avec un code HTTP 400.
- **Lot de maisons** : fichier CSV, une ligne invalide n'empêche pas les autres, fichier de résultats à télécharger.
- **Journaux** de chaque requête ; une requête invalide ne fait jamais tomber le serveur.

Routes, formats et erreurs : [`docs/API.md`](docs/API.md).

## Installation et lancement

Depuis la racine du dépôt :

```bash
python -m venv .venv
.venv\Scripts\activate                    # Linux ou macOS : source .venv/bin/activate
pip install -r m5-backend/requirements.txt
python m5-backend/scripts/export_models.py   # écrit les cinq modèles manquants (environ 5 secondes)
python m5-backend/app.py                      # http://127.0.0.1:5000
```

Le SVM est lu dans `m4-decision-tree/model/house_model.joblib` : il n'y a rien à entraîner pour lui. Sans
`export_models.py`, le serveur démarre quand même avec le seul SVM ; les autres modèles sont signalés
« indisponibles » (HTTP 503 si on les demande). Les fichiers `m5-backend/models/*.joblib` sont reconstruits
par le script et ne sont pas versionnés.

Pour utiliser le site de M6 avec ce serveur : `npm run build` dans `Frontend/`, puis ouvrir
<http://127.0.0.1:5000> ; ou bien, en développement, mettre `VITE_USE_MOCK=false` dans `Frontend/.env.local`
et lancer `npm run dev` (le serveur de développement relaie les appels vers le port 5000).

## Tests

```bash
python -m pytest m5-backend/tests
```

106 tests : validation, registre de modèles, routes, erreurs HTTP, CSV valide, invalide, vide et de 5 000
lignes, téléchargement. Ils fonctionnent sans lancer `export_models.py` (petits modèles ajustés dans un dossier
temporaire ; le SVM est le vrai modèle de M4).

## Contenu

```
m5-backend/
├── app.py                    point d'entrée
├── house_api/
│   ├── __init__.py           create_app(), gestion d'erreurs, journal des requêtes
│   ├── config.py             chemins, limites, variables d'environnement
│   ├── contract.py           contrat d'entrée lu dans feature_schema.json
│   ├── validation.py         contrôle d'une maison, alias yr_renovated → renovated
│   ├── registry.py           les six modèles, prédiction, métriques, importance des variables
│   ├── batch.py              lecture du CSV, prédiction par lot, fichier de résultats
│   ├── routes.py             les routes HTTP
│   ├── errors.py, logging_setup.py
├── scripts/export_models.py  exporte les cinq modèles non déployés par M4
├── sample_data/              sample_houses.csv, sample_houses_with_errors.csv
├── tests/                    106 tests
├── docs/API.md               documentation de l'API
└── docs/report/              section du rapport
```

## Décisions de conception

- **Prototype repris, pas fusionné tel quel.** La branche `m5-backend` repartait d'un ancien historique et
  supprimait 322 fichiers de l'ancien site ; le serveur a donc été refait à partir de `main`, en gardant
  les routes et le format de réponse du prototype (que le client de M6 utilise déjà).
- **Le site envoie `yr_renovated`, le modèle attend `renovated`.** Le prototype refusait ce payload ; le serveur
  applique la règle de M1 (`renovated = yr_renovated != 0`).
- **Rien n'est entraîné dans l'application.** Les modèles viennent de joblib ; le script d'export est exécuté
  hors ligne.
- **Prédiction par lot en un seul appel** au modèle (5 000 lignes avec le SVM : environ 6 secondes).
- **Pas de dépendance à `m3_tools` au démarrage** : il importe matplotlib et seaborn. Un test vérifie que le contrat
  du schéma reste identique aux constantes de M3.
