# Protocole de benchmark M4

Ce document décrit **exactement** ce que font les scripts M4. Il sert de
référence pour le rapport et pour la soutenance : chaque chiffre publié doit
pouvoir être retrouvé dans `results/` par une commande de ce document.

## 1. Données et contrat

| Élément | Valeur |
|---|---|
| Source | `m3-preprocessing/data/labeled/house_labeled.csv` |
| Lignes | 21 428 |
| Cible | `price_category` ∈ {0, 1, 2, 3} |
| Split officiel | `m3-preprocessing/data/split/` (80 / 20, stratifié, `random_state=42`) |
| Train | 17 142 lignes |
| Test | 4 286 lignes |
| Features | 15 colonnes de `FEATURE_ORDER` |
| Catégorielle | `zipcode`, lue en texte |
| Numériques | 14 colonnes, dont `price` |

### Variables exclues (fuite de cible)

`price_per_sqft`, `size_bucket`, `peer_median`, `peer_level`, `ratio`,
`price_category`.

Ces colonnes sont utilisées par M2 pour **construire** la cible. Les laisser
entrer dans `X` reviendrait à donner la réponse au modèle. Le test
`tests/test_contract.py` échoue si l'une d'elles réapparaît.

### Le prix reste une feature

Le prix demandé est l'information centrale de l'application : l'utilisateur
saisit un bien et son prix, le modèle dit si ce prix est raisonnable **pour ce
bien**. Le retirer reviendrait à changer le problème. L'ablation `no_price`
quantifie précisément sa contribution.

### Valeurs manquantes

- Numériques : imputation par la **médiane** (apprise sur le train de chaque
  fold, jamais sur le test).
- `zipcode` : imputation par la modalité la plus fréquente, puis one-hot avec
  `handle_unknown="ignore"` (un zipcode inconnu produit un vecteur nul, sans
  crash).
- `price` : obligatoire et strictement positif, validé par `prepare_input()`
  avant toute prédiction.

## 2. Modèles comparés

Les **six familles exigées par le cahier des charges** :

| Famille | Implémentation | Prétraitement |
|---|---|---|
| Zero-R | `DummyClassifier(strategy="most_frequent")` | aucun |
| K-NN | `KNeighborsClassifier` | `StandardScaler` |
| Decision Tree | `DecisionTreeClassifier` | aucun |
| Random Forest | `RandomForestClassifier` | aucun |
| Naive Bayes | `GaussianNB` | aucun |
| SVM | `SVC` | `StandardScaler` |

`MultinomialNB` est conservé en **annexe** : il suppose des variables
strictement positives et convient mal aux variables continues centrées ; il
est utile comme point de comparaison interne à la famille Naive Bayes, pas
comme second modèle principal.

Chaque modèle est un `Pipeline(prep, clf)` unique, sérialisé avec son
prétraitement : M5 n'a rien à recoder.

## 3. Optimisation

- `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` pour **tous**
  les modèles réglables.
- Score optimisé : **F1 macro** (la classe 3 représente 6,4 % du jeu de
  données, l'accuracy seule est trompeuse).
- `GridSearchCV` pour les grilles petites et exhaustives (KNN, GaussianNB,
  MultinomialNB) et pour la grille RBF ciblée du SVM après la recherche large.
- `RandomizedSearchCV` pour les grilles larges (Decision Tree, Random Forest,
  SVM), avec `random_state=42`.
- Le **test set n'est jamais utilisé pendant la recherche** d'hyperparamètres :
  il n'est évalué qu'après la sélection par validation croisée, pour le
  rapport.
- Le meilleur modèle est **refit sur tout le train** avec les paramètres
  retenus.

### Grilles

| Modèle | Grille |
|---|---|
| KNN | `n_neighbors ∈ {3,5,7,11,15,21}`, `weights ∈ {uniform,distance}`, `metric ∈ {euclidean,manhattan}` |
| Decision Tree | `criterion ∈ {gini,entropy}`, `max_depth ∈ {6,8,10,12,16,20,None}`, `min_samples_split ∈ {2,5,10,20,30}`, `min_samples_leaf ∈ {1,2,5,10,20}`, `class_weight ∈ {None,balanced}`, `ccp_alpha ∈ {0, alpha_CV}` |
| Random Forest | `n_estimators ∈ {150,250}`, `max_depth ∈ {10,16,None}`, `min_samples_leaf ∈ {1,3,5}`, `max_features ∈ {sqrt,log2}`, `class_weight ∈ {None,balanced_subsample}`, 8 tirages |
| GaussianNB | `var_smoothing ∈ {1e-11 … 1e-5}` |
| MultinomialNB | `alpha ∈ {0.01,0.1,0.5,1,2,5}` |
| SVM | `kernel ∈ {rbf,linear,poly}` (étude dédiée), `C ∈ {10,30,100}`, `gamma ∈ {0.003,0.01,0.03}`, `class_weight ∈ {None,balanced}`, 4 tirages RBF |

## 4. Métriques

Pour chaque modèle :

- accuracy et **balanced accuracy** ;
- précision, rappel et F1 **macro** et **pondéré** ;
- **F1 macro en validation croisée** : moyenne ± écart-type sur 5 plis ;
- **ROC-AUC one-vs-rest macro** et par classe ;
- **Quadratic Weighted Kappa** (adapté à une cible ordonnée) ;
- **top-2 accuracy** (le modèle a-t-il la bonne classe dans ses deux
  meilleures probabilités ?) ;
- log-loss et Brier score pour les modèles probabilistes ;
- matrice de confusion brute **et** normalisée ;
- rapport par classe (`precision`, `recall`, `f1-score`, `support`) ;
- temps d'entraînement et taille du modèle.

## 5. Decision Tree : analyse approfondie

Le Decision Tree est le modèle imposé par le sujet initial ; il est donc
étudié au-delà du simple tuning :

1. **Gini vs Entropy** à profondeur fixe puis après tuning.
2. **Courbe de validation `max_depth`** : met en évidence le sur-apprentissage
   (l'arbre par défaut atteint 53 niveaux et 3 734 feuilles).
3. **Courbe `min_samples_leaf`**.
4. **Élagage par coût-complexité** : `cost_complexity_pruning_path`, sélection
   de `ccp_alpha` par validation croisée 5 plis, comparaison arbre élagué /
   non élagué.
5. **Learning curve** : le modèle manque-t-il de données ou de capacité ?
6. **Visualisation** des 3 premiers niveaux + statistiques de l'arbre complet.
7. **Importances** par impureté, avec agrégation des one-hot `zipcode` en une
   seule variable, et **permutation importance** du modèle déployé.
8. **`class_weight`** : mesure du compromis rappel classe 3 / accuracy.

## 7. Études complémentaires (KNN et SVM)

- **KNN** : courbe de K (3 → 45) et comparaison euclidienne / Manhattan sur un
  échantillon stratifié de 5 000 logements, en 5 plis.
- **SVM** : comparaison des noyaux RBF, linéaire, polynomial degré 2 et 3 à
  hyperparamètres fixés, sur 6 000 logements, en 5 plis.

Ces études ne remplacent pas la recherche principale : elles expliquent les
choix de distance et de noyau.

## 6. Comparaison statistique

- **McNemar** (test binomial exact sur les paires discordantes) entre le
  modèle retenu et chaque concurrent, sur les prédictions de test.
- **Bootstrap 500 rééchantillonnages** de la différence de F1 macro, avec
  intervalle de confiance à 95 %.
- Les scores par pli sont conservés dans `results/cv_scores_*.csv` pour audit.

## 8. Ablations et audit de généralisation

| Variante | Question |
|---|---|
| `full` | référence |
| `no_price` | le prix est-il indispensable ? |
| `no_zipcode` | la localisation apporte-t-elle de l'information ? |
| `no_sqft_living` | la surface apporte-t-elle de l'information ? |
| `price_only` | le modèle fait-il mieux qu'une règle sur le prix seul ? |

**Split groupé par zipcode** : entraînement sur 80 % des zipcodes, test sur les
20 % jamais vus. C'est l'audit le plus important : il vérifie que le modèle ne
se contente pas de mémoriser les médianes de prix par quartier.

**Perturbation du prix** : pour une maison fixe, on multiplie le prix par
0,5 → 2,0 et on vérifie que la classe prédite est monotone.

## 9. Reproductibilité

```bash
python m4-decision-tree/scripts/run_experiments.py --stage default
python m4-decision-tree/scripts/run_experiments.py --stage dt
python m4-decision-tree/scripts/run_experiments.py --stage tune
python m4-decision-tree/scripts/run_experiments.py --stage svm
python m4-decision-tree/scripts/run_experiments.py --stage final
python m4-decision-tree/scripts/run_experiments.py --stage extras
```

Versions : `scikit-learn==1.9.1`, `pandas==3.0.6`, `numpy==2.5.5`,
`Python 3.14`. Le fichier `requirements.txt` du dossier M4 verrouille
l'environnement complet.

## 10. Limites assumées

- La cible est construite par rapport aux médianes de zipcode : le modèle
  apprend donc en partie une règle locale. Le split groupé quantifie cette
  dépendance.
- Le jeu de données couvre le comté de King (Washington) : les prédictions hors
  de cette zone n'ont pas de garantie.
- Le SVM est peu interprétable ; le Decision Tree et les importances servent
  d'explication.
- Les probabilités du SVM sont calibrées par Platt (`probability=True`) ; le
  Brier score est fourni pour que M5 sache à quel point elles sont fiables.
