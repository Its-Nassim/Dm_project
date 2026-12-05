# M4 — Modélisation, optimisation et comparaison des six algorithmes

## 7.1 Objectif et protocole

Le module M4 répond à la rubrique **1.3 à 1.5** du cahier des charges : mettre
en œuvre les **six familles d'algorithmes** imposées, les optimiser avec une
validation croisée à au moins cinq plis, puis comparer leurs performances avec
des métriques adaptées à un problème déséquilibré et ordonné.

Le jeu de données et le découpage sont ceux de M3 : 21 428 logements, split
stratifié 80 / 20 (17 142 train, 4 286 test), `random_state=42`. Les cinq
colonnes qui ont servi à construire la cible (`price_per_sqft`, `size_bucket`,
`peer_median`, `peer_level`, `ratio`) sont exclues. Le prix demandé reste une
feature : c'est l'information que l'application doit évaluer.

Chaque modèle est un `Pipeline` scikit-learn complet (imputation médiane,
one-hot du `zipcode`, mise à l'échelle éventuelle, classifieur). Le pipeline
étant ré-ajusté à l'intérieur de chaque pli, aucune statistique du pli de
validation ne fuit dans l'entraînement.

**Métrique principale : F1 macro.** La classe 3 (`Too over priced`) ne
représente que 6,4 % des logements ; l'accuracy seule récompense un modèle qui
prédit toujours la classe majoritaire. Le F1 macro donne le même poids aux
quatre classes. Le **Quadratic Weighted Kappa** et le **top-2 accuracy** sont
ajoutés parce que la cible est ordonnée.

## 7.2 Résultats avec les paramètres par défaut

| model | accuracy | balanced_accuracy | f1_macro | roc_auc_ovr_macro | cv_f1_macro_mean | cv_f1_macro_std |
|---|---|---|---|---|---|---|
| Zero-R | 0.586 | 0.250 | 0.185 | 0.500 | 0.185 | 0.000 |
| KNN | 0.599 | 0.411 | 0.439 | 0.730 | 0.440 | 0.012 |
| Decision Tree | 0.678 | 0.600 | 0.604 | 0.732 | 0.574 | 0.006 |
| Random Forest | 0.702 | 0.514 | 0.563 | 0.877 | 0.550 | 0.013 |
| GaussianNB | 0.596 | 0.339 | 0.331 | 0.697 | 0.320 | 0.009 |
| MultinomialNB | 0.592 | 0.290 | 0.261 | 0.658 | 0.265 | 0.010 |
| SVM | 0.711 | 0.507 | 0.557 | 0.879 | 0.536 | 0.013 |

![Comparaison des modèles par défaut](../figures/m4_default_comparison.png)

Zero-R illustre le piège de l'accuracy : 58,6 % de bonnes réponses en
prédisant toujours la classe 1, mais un F1 macro de 0,185. Le Decision Tree
(0,604), le Random Forest (0,563) et le SVM (0,557) dépassent 0,55 de F1
macro. Le SVM par défaut (C=1, gamma=scale) reste loin de son potentiel : le
tuning le porte à 0,803 en validation croisée.

## 7.3 Optimisation

Tous les modèles réglables sont optimisés en F1 macro avec
`StratifiedKFold(n_splits=5, shuffle=True, random_state=42)`. Les grilles
exhaustives utilisent `GridSearchCV` (KNN, GaussianNB, MultinomialNB) ; les
grilles larges utilisent `RandomizedSearchCV` avec `random_state=42`
(Decision Tree, Random Forest, SVM). Pour le SVM, une recherche aléatoire
large sur le noyau RBF est suivie d'une grille ciblée sur (C, gamma), qui
retient le couple final. Le jeu de test n'est jamais utilisé pendant la
recherche.

| Modèle | F1 macro CV | Paramètres retenus |
|---|---:|---|
| KNN | 0.4801 | `metric=manhattan`, `n_neighbors=5`, `weights=distance` |
| Random Forest | 0.5862 | `n_jobs=1`, `n_estimators=150`, `min_samples_leaf=3`, `max_features=sqrt`, `max_depth=None`, `class_weight=balanced_subsample` |
| GaussianNB | 0.3309 | `var_smoothing=1.000e-11` |
| MultinomialNB (annexe) | 0.2660 | `alpha=0.01` |
| SVM | 0.8030 | `C=100`, `cache_size=2000`, `class_weight=None`, `gamma=0.01`, `kernel=rbf` |
| Decision Tree | 0.5839 | `ccp_alpha=1.342e-04` |

### 7.3.1 Modèles tunés

| model | accuracy | balanced_accuracy | f1_macro | roc_auc_ovr_macro | cv_f1_macro_mean | cv_f1_macro_std |
|---|---|---|---|---|---|---|
| KNN (tuned) | 0.622 | 0.450 | 0.480 | 0.748 | 0.480 | 0.011 |
| Random Forest (tuned) | 0.644 | 0.623 | 0.586 | 0.865 | 0.586 | 0.008 |
| GaussianNB (tuned) | 0.598 | 0.348 | 0.345 | 0.709 | 0.331 | 0.012 |
| MultinomialNB (tuned) | 0.592 | 0.289 | 0.260 | 0.658 | 0.266 | 0.010 |
| SVM (tuned) | 0.852 | 0.783 | 0.810 | 0.958 | 0.803 | 0.008 |
| Decision Tree (tuned) | 0.683 | 0.584 | 0.600 | 0.799 | 0.584 | 0.011 |

### 7.3.2 KNN : impact de K et de la distance

Le K-NN n'a pas d'hypothèse paramétrique : sa performance dépend du nombre de
voisins et de la métrique de distance. Pour isoler cet effet, K varie de 3 à
45 et deux distances sont comparées (euclidienne et Manhattan), sur un
échantillon stratifié de 5 000 logements et avec la même validation croisée
5 plis.

| k | euclidean | manhattan |
|---|---|---|
| 3 | 0.450 | 0.460 |
| 5 | 0.460 | 0.467 |
| 7 | 0.452 | 0.460 |
| 11 | 0.448 | 0.457 |
| 15 | 0.438 | 0.441 |
| 21 | 0.424 | 0.425 |
| 31 | 0.401 | 0.408 |
| 45 | 0.382 | 0.381 |

![Impact de K et de la distance sur le KNN](../figures/m4_knn_k_curve.png)

Un K trop petit mémorise le bruit ; un K trop grand lisse les frontières et
fait chuter le F1. La grille exhaustive sur le train complet retient
**Manhattan, k = 5** (F1 CV 0,4801) : la distance de Manhattan est légèrement
plus robuste que l'euclidienne dans cet espace de 84 dimensions après
normalisation Z-score.

### 7.3.3 SVM : comparaison des noyaux

Le cahier des charges demande d'évaluer les noyaux RBF, linéaire et
polynomial. La recherche principale retient le meilleur couple (C, gamma) en
RBF ; les quatre noyaux sont ensuite comparés à hyperparamètres fixés sur
6 000 logements, toujours en 5 plis.

| model | degree | cv_f1_mean | cv_f1_std | fit_time_s |
|---|---|---|---|---|
| rbf |  | 0.777 | 0.016 | 20.720 |
| linear |  | 0.687 | 0.006 | 124.250 |
| poly-2 | 2 | 0.399 | 0.004 | 32.050 |
| poly-3 | 3 | 0.357 | 0.009 | 35.160 |

![Comparaison des noyaux SVM](../figures/m4_svm_kernels.png)

Le noyau RBF reste le meilleur : il capture les frontières non linéaires entre
les quatre classes, alors que le noyau linéaire ne peut pas séparer les
niveaux de prix. Le noyau polynomial, plus coûteux que le RBF et nettement
moins performant (F1 < 0,40), ne rattrape pas ce déficit.

## 7.4 Decision Tree : analyse approfondie

Le Decision Tree est le modèle imposé par le sujet initial ; il est donc
étudié au-delà du simple tuning.

### 7.4.1 Gini vs Entropy

Les deux critères sont comparés à profondeur fixée. La différence reste
faible (moins de 0,02 de F1 macro), ce qui justifie de laisser le critère
dans la grille plutôt que de le supposer.

![Gini vs Entropy](../figures/m4_dt_gini_entropy.png)

### 7.4.2 Sur-apprentissage et profondeur

La courbe de validation montre le mécanisme d'apprentissage : le score
d'entraînement monte jusqu'à 1,0 quand la profondeur augmente, alors que le
score de validation plafonne autour de 0,57. L'arbre par défaut atteint
**53 niveaux et 3 734 feuilles** ; il mémorise des seuils très fins.

![Courbe de validation max_depth](../figures/m4_dt_validation_max_depth.png)

La contrainte sur `min_samples_leaf` produit le même diagnostic : au-delà de
quelques dizaines d'observations par feuille, le modèle sous-apprend.

![Courbe de validation min_samples_leaf](../figures/m4_dt_validation_min_leaf.png)

### 7.4.3 Élagage par coût-complexité

`cost_complexity_pruning_path` fournit une suite d'arbres emboîtés. Pour
chaque `ccp_alpha`, le F1 macro est mesuré en validation croisée 5 plis, en
même temps que le nombre de feuilles restantes. L'alpha retenu est
**0.000134228**, pour un F1 macro de validation de **0.5839**.

![Sélection de ccp_alpha](../figures/m4_dt_ccp_alpha.png)

L'élagage réduit l'arbre de **3 734 à 1130 feuilles** (profondeur
53 → 30) et **augmente** le F1 macro en validation croisée
(0,574 → 0.5839). C'est un gain de généralisation : l'arbre non élagué
mémorisait des seuils propres au train. Sur le test, le F1 reste autour de
0.6001, ce qui confirme que le gain principal est la simplicité et la
stabilité, pas un bond de score.

![Arbre élagué, trois premiers niveaux](../figures/m4_dt_tree.png)

### 7.4.4 Importances

Les colonnes one-hot du `zipcode` sont agrégées en une seule variable, sinon
l'importance de la localisation serait diluée sur 70 colonnes.

![Importances du Decision Tree](../figures/m4_dt_importances.png)

### 7.4.5 Courbe d'apprentissage

![Learning curve du Decision Tree](../figures/m4_dt_learning_curve.png)

Le score de validation progresse encore avec la taille du train : le Decision
Tree manque de données plus que de capacité. Le SVM reste néanmoins meilleur à
volume égal.

## 7.5 Comparaison finale des six familles

Le tableau retient, pour chaque famille, la meilleure version obtenue par
validation croisée. Le test set n'a jamais servi à choisir les
hyperparamètres : il est évalué après la sélection, pour le rapport.

| model | accuracy | balanced_accuracy | f1_macro | roc_auc_ovr_macro | cv_f1_macro_mean | cv_f1_macro_std |
|---|---|---|---|---|---|---|
| Zero-R | 0.586 | 0.250 | 0.185 | 0.500 | 0.185 | 0.000 |
| KNN (tuned) | 0.622 | 0.450 | 0.480 | 0.748 | 0.480 | 0.011 |
| Decision Tree (tuned) | 0.683 | 0.584 | 0.600 | 0.799 | 0.584 | 0.011 |
| Random Forest (tuned) | 0.643 | 0.623 | 0.586 | 0.865 | 0.586 | 0.008 |
| GaussianNB (tuned) | 0.598 | 0.348 | 0.345 | 0.709 | 0.331 | 0.012 |
| SVM (tuned) | 0.852 | 0.783 | 0.810 | 0.968 | 0.803 | 0.008 |

![Comparaison finale](../figures/m4_all_models_comparison.png)

Le **SVM** est le meilleur modèle en F1 macro de validation
(**0.8030 ± 0.0075**) comme sur le test (**F1 = 0.8095**,
accuracy = 0.8521, ROC-AUC = 0.9681, QWK = 0.8659). Il est
retenu pour le déploiement. Le Decision Tree reste le modèle d'interprétation.

Le SVM final est réajusté avec `probability=True` pour exposer des
probabilités ; ce réajustement explique un ROC-AUC de 0.9681 dans le
tableau final, contre 0,958 avec les scores de décision du modèle tuné.

### 7.5.1 Matrices de confusion et courbes ROC

![Matrice de confusion du modèle final](../figures/m4_final_confusion.png)

![Courbes ROC un-contre-tous](../figures/m4_roc_curves.png)

![Courbes précision-rappel et calibration, classe 3](../figures/m4_pr_curves_class3.png)

### 7.5.2 Analyse par classe

| Classe | precision | recall | f1-score | support |
|---|---|---|---|---|
| 0 - Cheaper | 0.868 | 0.789 | 0.826 | 815 |
| 1 - Reasonable | 0.869 | 0.928 | 0.898 | 2512 |
| 2 - Over priced | 0.752 | 0.707 | 0.728 | 685 |
| 3 - Too over priced | 0.882 | 0.708 | 0.785 | 274 |

La classe 3 est la plus difficile pour tous les modèles : elle est
minoritaire (6,4 %) et frontalière avec la classe 2. C'est précisément pour
cela que le F1 macro, et non l'accuracy, sert de critère de sélection.

## 7.6 Les écarts sont-ils significatifs ?

| Comparé à | mcnemar_p | winner_only_correct | other_only_correct | f1_diff_bootstrap_lo95 | f1_diff_bootstrap_hi95 |
|---|---|---|---|---|---|
| Zero-R | 5.3e-214 | 181 | 1321 | 0.6095 | 0.6395 |
| KNN (tuned) | 7.0e-174 | 189 | 1174 | 0.3078 | 0.3532 |
| Decision Tree (tuned) | 3.9e-103 | 242 | 968 | 0.1882 | 0.2346 |
| Random Forest (tuned) | 5.2e-141 | 232 | 1126 | 0.2052 | 0.2429 |
| GaussianNB (tuned) | 1.8e-204 | 173 | 1262 | 0.4409 | 0.4872 |

McNemar teste les paires discordantes sur le test ; le bootstrap fournit un
intervalle de confiance à 95 % de la différence de F1 macro. Un intervalle
qui exclut zéro indique un écart robuste à l'échantillonnage du test.

## 7.7 Ablations

Les ablations sont mesurées sur un Decision Tree volontairement simple
(profondeur 10, `min_samples_leaf=5`, classes équilibrées), assez rapide pour
être réévalué cinq fois. Elles isolent la contribution de chaque variable.
Le SVM déployé est ensuite analysé par permutation importance.

| Variante | n_features | cv_f1_mean | cv_f1_std | test_f1 |
|---|---|---|---|---|
| full | 15 | 0.505 | 0.018 | 0.495 |
| no_price | 14 | 0.408 | 0.008 | 0.413 |
| no_zipcode | 14 | 0.493 | 0.014 | 0.480 |
| no_sqft_living | 14 | 0.478 | 0.018 | 0.470 |
| price_only | 1 | 0.248 | 0.010 | 0.239 |

![Ablations](../figures/m4_ablation.png)

Retirer le prix fait perdre près de 8 points de F1 (0,495 → 0,413) : c'est
bien la variable centrale du problème. Retirer le `zipcode` (0,480) ou la
surface (0,470) coûte encore 1,4 à 2,4 points, ce qui confirme que le modèle
combine prix, taille et localisation.

## 7.8 Généralisation à des quartiers inconnus

Le split officiel est aléatoire : un même zipcode peut apparaître dans le
train et dans le test, ce qui surestime la généralisation. Un
`GroupShuffleSplit` par `zipcode` entraîne sur 80 % des codes postaux et teste
sur les 20 % jamais vus. Le F1 macro tombe à **0.3757** : c'est la
borne basse réaliste du modèle sur une nouvelle zone géographique.

## 7.9 Modèle déployé

Le pipeline final est sérialisé avec son prétraitement dans
`m4-decision-tree/model/house_model.joblib` (5.81 Mo). Les
métadonnées (`model_metadata.json`) enregistrent la version de scikit-learn,
les paramètres, les métriques, l'ordre des features et les colonnes exclues.

Le modèle est rechargé dans un **processus neuf** (`load_test.txt`), et la
suite de tests couvre un lot, un zipcode inconnu (`99999`) et des prix
invalides (0, négatif, manquant, non numérique). La perturbation du prix pour
une même maison vérifie la monotonie : à bien fixé, un prix plus élevé ne peut
pas être classé « moins cher ».

![Permutation importance du modèle déployé](../figures/m4_permutation_importance.png)

## 7.10 Limites

- La cible est construite à partir de `price`, `sqft_living` et `zipcode` :
  le modèle apprend en partie la règle de M2. Les ablations quantifient cette
  dépendance, mais elles ne la suppriment pas.
- Le jeu couvre le comté de King (Washington) : aucune garantie hors de cette
  zone.
- La classe 3 reste mal rappelée ; un coût métier asymétrique (faux négatif
  plus grave qu'un faux positif) devrait guider un seuil de décision, ce que
  le projet ne fournit pas.
- Le SVM est peu interprétable ; le Decision Tree et les importances servent
  d'explication.
- Les probabilités du SVM sont calibrées par Platt (`probability=True`) ; le
  log-loss est fourni pour que M5 connaisse leur fiabilité.

## 7.11 Reproductibilité

```bash
pip install -r m4-decision-tree/requirements.txt
python m4-decision-tree/scripts/run_experiments.py --stage default
python m4-decision-tree/scripts/run_experiments.py --stage dt
python m4-decision-tree/scripts/run_experiments.py --stage tune
python m4-decision-tree/scripts/run_experiments.py --stage svm
python m4-decision-tree/scripts/run_experiments.py --stage final
python m4-decision-tree/scripts/run_experiments.py --stage extras
python -m pytest m4-decision-tree/tests -q
```

Chaque étape écrit ses tableaux dans `m4-decision-tree/results/`, ses figures
dans `m4-decision-tree/docs/figures/` et son modèle dans
`m4-decision-tree/model/`. Le notebook `M4_decision_tree.ipynb` recharge ces
artefacts et s'exécute de haut en bas sans état caché.
