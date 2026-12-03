# Section 4 — Entraînement et optimisation des modèles (M4)

## 4.1 Modèles comparés

Six familles de classifieurs ont été comparées sur le split officiel de M3
(`data/split/`, test_size=0.2, stratify=y, random_state=42) :
K-NN, Decision Tree, Random Forest, Gaussian Naïve Bayes, Multinomial Naïve
Bayes et SVM. La baseline Zero-R (M3) sert de référence minimale. Tous les
modèles utilisent le pipeline `make_model_pipeline()` de `m3_tools` (imputation
médiane pour le numérique, mode + one-hot pour `zipcode`).

**Version scikit-learn** : `1.9.1` (fixée dans `requirements.txt`).

## 4.2 Performances avant tuning (paramètres par défaut)

| Modèle | Accuracy | F1 macro | AUC macro | CV F1 macro |
|---|---|---|---|---|
| Zero-R | 0.586 | 0.185 | 0.500 | 0.185 |
| KNN | 0.599 | 0.439 | 0.730 | 0.440 |
| Decision Tree | 0.678 | 0.604 | 0.732 | 0.574 |
| Random Forest | 0.702 | 0.563 | 0.877 | 0.550 |
| GaussianNB | 0.596 | 0.331 | 0.697 | 0.320 |
| MultinomialNB | 0.592 | 0.261 | 0.658 | 0.265 |
| SVM | 0.711 | 0.557 | 0.869 | 0.536 |

Le Decision Tree et le Random Forest dépassent Zero-R de +42 et +38 points
de F1 macro dès les paramètres par défaut. KNN, GaussianNB et MultinomialNB
sont proches ou en-dessous de Zero-R en F1 macro (malgré une accuracy
supérieure — signe que ces modèles ne détectent pas les classes minoritaires).

## 4.3 Optimisation

Optimisation en **F1 macro** (classe 3 = 6.4 %, accuracy trompeuse) avec
GridSearchCV cv=5, sauf SVM en RandomizedSearchCV (n_iter=20) pour limiter
le temps de calcul.

**Hyperparamètres retenus** :

| Modèle | Meilleurs paramètres |
|---|---|
| KNN | `metric=manhattan, n_neighbors=5, weights=distance` |
| Decision Tree | `criterion=gini, max_depth=None, min_samples_leaf=1, min_samples_split=2` |
| Random Forest | `n_estimators=400, max_features=sqrt, max_depth=None, min_samples_leaf=1` |
| GaussianNB | `var_smoothing=1e-11` |
| MultinomialNB | `alpha` (via GridSearch) |
| SVM | `C, gamma, kernel, class_weight` (via RandomizedSearch, n_iter=20) |

**Observation importante** : le Decision Tree tuné retrouve **exactement les
paramètres par défaut** et les mêmes scores — l'élagage par cost-complexity
(`ccp_alpha`) n'a pas amélioré la CV. Cela suggère que le jeu de données est
suffisamment grand pour qu'un arbre non élagué généralise correctement.

## 4.4 Performances après tuning (test set)

| Modèle | Accuracy | F1 macro | AUC macro | CV F1 macro |
|---|---|---|---|---|
| KNN (tuné) | 0.622 | 0.480 | 0.748 | 0.480 |
| Decision Tree (tuné) | 0.678 | 0.604 | 0.732 | 0.574 |
| Random Forest (tuné) | 0.703 | 0.557 | 0.884 | 0.554 |
| GaussianNB (tuné) | 0.598 | 0.345 | 0.709 | 0.331 |
| MultinomialNB (tuné) | 0.592 | 0.260 | 0.658 | 0.266 |
| **SVM (tuné)** | **0.852** | **0.810** | **0.942** | **0.803** |

![Comparaison des modèles](../figures/m4_all_models_comparison.png)

Le **SVM surclasse nettement tous les autres modèles** : +20,6 points de F1
macro sur le 2ᵉ (Decision Tree) et +62,5 points sur Zero-R. Le gain se
confirme en CV (0.803 ± 0.008) → pas d'overfit. Son AUC macro de 0.942
témoigne d'une excellente discrimination probabiliste entre les 4 classes.

## 4.5 Matrices de confusion

![Matrices de confusion](../figures/m4_confusion_matrices.png)

L'analyse des matrices montre que :
- La classe 3 (`Too over priced`) est **la plus difficile** pour tous les modèles
  (6.4 % des données, rappel souvent < 0.5).
- Les classes 1 et 2 (Reasonable / Over priced) sont les mieux détectées.
- SVM réduit significativement les confusions entre classes 1, 2 et 3 par
  rapport aux autres modèles.

## 4.6 Modèle retenu

**Le SVM (pipeline complet)** est retenu pour le déploiement, avec :

- **F1 macro** : 0.810
- **Accuracy** : 0.852
- **AUC macro** : 0.942
- **CV F1 macro** : 0.803 ± 0.008

Il est choisi pour son **excellente performance globale** et sa **stabilité
en validation croisée**. Le fait que son accuracy (0.852) et son F1 macro
(0.810) soient proches confirme qu'il ne sacrifie pas les classes
minoritaires pour maximiser l'accuracy.

![Learning curve du meilleur modèle](../figures/m4_best_learning_curve.png)

La learning curve du SVM montre que les courbes train et validation
convergent vers la même valeur (~0.85), signe d'un modèle bien calibré, sans
overfit ni underfit. Ajouter davantage de données apporterait un gain
marginal.

## 4.7 Interprétation (Decision Tree et Random Forest)

Bien que le SVM soit retenu pour la performance, l'analyse des modèles à
base d'arbres reste pertinente pour l'interprétabilité :

![Arbre de décision](../figures/m4_dt_tree.png)
![Importance des features (DT)](../figures/m4_dt_importances.png)
![Importance des features (RF)](../figures/m4_rf_importances.png)

**Top 5 features les plus influentes (DT)** :

| Rang | Feature | Importance |
|---|---|---|
| 1 | `price` | 0.218 |
| 2 | `sqft_living` | 0.152 |
| 3 | `sqft_lot` | 0.104 |
| 4 | `yr_built` | 0.071 |
| 5 | `sqft_above` | 0.055 |

Le prix demandé (`price`) est la variable la plus importante — ce qui est
**attendu** puisque la cible `price_category` est construite via le ratio
`prix / prix_médian du groupe de pairs`. **Il ne s'agit pas d'une fuite de
données** : les colonnes auxiliaires (`peer_median`, `ratio`) ont bien été
exclues de X. Le prix est une feature légitime car il est nécessaire à la
prédiction ("cette maison est-elle trop chère ?").

La surface habitable (`sqft_living`) et la surface du terrain (`sqft_lot`)
sont les 2ᵉ et 3ᵉ features, ce qui est cohérent avec la logique métier
(une maison plus grande à prix égal est plus avantageuse).

⚠️ **Limite d'interprétation** : le prix étant à la fois feature d'entrée
et composant de la cible, une interprétation causale du type "augmenter le
prix de X€ change la catégorie" serait abusive. Le modèle capture une
relation comparative, pas causale.

## 4.8 Limites et perspectives

- **Classe 3 minoritaire** (`Too over priced`, 6.4 %) : rappel limité pour
  tous les modèles, y compris SVM. Une stratégie de sur-échantillonnage
  (SMOTE) ou un `class_weight="balanced"` plus agressif pourrait améliorer
  ce point, au prix d'une accuracy globale légèrement inférieure.
- **Random Forest non déployable en l'état** : 387 MB sur disque
  (`n_estimators=400` + arbres non limités). Un `max_depth` plus faible
  réduirait la taille à ~20 MB, au prix de 1-2 points de F1.
- **MultinomialNB sous-optimal** : hypothèse de comptage inadaptée aux
  features continues mises à l'échelle — inclus par souci de complétude.
- **Split unique (80/20)** : la variabilité inter-splits peut atteindre
  ±1-2 points. Une validation croisée répétée (`RepeatedStratifiedKFold`)
  renforcerait la robustesse du classement.
- **`zipcode` à 70 modalités one-hot** : contribue à la complexité du SVM
  (temps d'inférence ~50ms vs ~1ms pour un DT). Acceptable pour une app de
  démonstration.

## 4.9 Conclusion

**Le SVM est le modèle retenu** pour le déploiement, avec un F1 macro de
0.810 (vs 0.604 pour le Decision Tree et 0.185 pour Zero-R). Le pipeline
complet (preprocessing + classifieur) est exporté dans
`m4-decision-tree/model/house_model.joblib` et sera intégré par M5 dans
l'application Flask. **Version scikit-learn : 1.9.1** — critique pour
assurer la compatibilité au chargement côté backend.