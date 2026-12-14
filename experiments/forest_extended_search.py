"""E15 - La forêt aléatoire de M4 a-t-elle été assez réglée ?

M4 a tiré 8 réglages au hasard, avec peu de variables examinées par nœud (``sqrt`` ou
``log2``). Ce script en tire 40 dans un espace plus large, avec la même validation
croisée (cinq plis stratifiés, même graine, F1 macro). Le meilleur tirage est au bord de
cet espace (80 % des colonnes) : une grille ciblée de 8 réglages cherche donc autour de lui
et au-delà.

Le réglage est choisi par validation croisée uniquement : le jeu de test ne sert qu'à
évaluer le résultat. Les fichiers de M4 et le modèle exporté ne changent pas.

    python experiments/forest_extended_search.py
"""
from __future__ import annotations

import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, StratifiedKFold

from common import RANDOM_STATE, RESULTS, load_split, make_model_pipeline
from rule_baseline import M4_RESULTS, tuned_model

DRAWS = 40
SPACE = {
    "clf__max_features": ["sqrt", 0.2, 0.4, 0.6, 0.8],  # part des colonnes examinées par nœud
    "clf__max_depth": [12, 20, None],
    "clf__min_samples_leaf": [1, 2, 3, 5],
    "clf__class_weight": [None, "balanced", "balanced_subsample"],
}
# Grille ciblée ; la profondeur et la pondération gardent les valeurs du meilleur tirage
TARGETED = {"clf__max_features": [0.7, 0.8, 0.9, 1.0], "clf__min_samples_leaf": [1, 2]}


def forest(**params):
    """Forêt de 200 arbres ; un seul processus par arbre, car la recherche est déjà parallèle."""
    return make_model_pipeline("Random Forest").set_params(
        clf__n_estimators=200, clf__n_jobs=1, **params)


def mcnemar(ok_a, ok_b) -> dict:
    """Test exact de McNemar : logements que l'un des deux modèles est seul à bien classer."""
    only_a, only_b = int((ok_a & ~ok_b).sum()), int((ok_b & ~ok_a).sum())
    return {"seul_juste": only_a, "autre_seul_juste": only_b,
            "p": binomtest(only_a, only_a + only_b).pvalue if only_a + only_b else 1.0}


def results(search, stage: str) -> pd.DataFrame:
    """Un réglage par ligne, avec son score de validation croisée."""
    params, scores = pd.DataFrame(search.cv_results_["params"]), search.cv_results_
    table = params.reindex(columns=list(SPACE)).rename(columns=lambda name: name.removeprefix("clf__"))
    return table.assign(etape=stage, cv_f1_mean=scores["mean_test_score"],
                        cv_f1_std=scores["std_test_score"], fit_time_s=scores["mean_fit_time"])


def main() -> None:
    X, X_test, y, y_test = load_split()
    options = {"cv": StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE),
               "scoring": "f1_macro", "n_jobs": 6, "refit": False, "verbose": 2}
    draw = RandomizedSearchCV(forest(), SPACE, n_iter=DRAWS, random_state=RANDOM_STATE, **options)
    draw.fit(X, y)
    fixed = {name: [value] for name, value in draw.best_params_.items() if name not in TARGETED}
    grid = GridSearchCV(forest(), fixed | TARGETED, **options).fit(X, y)

    table = pd.concat([results(draw, "tirage"), results(grid, "grille ciblée")])
    table = table.sort_values("cv_f1_mean", ascending=False, kind="stable")
    table.round(5).to_csv(RESULTS / "forest_extended_search.csv", index=False)
    print(table.round(4).to_string(index=False), flush=True)
    best = max((draw, grid), key=lambda search: search.best_score_)

    truth = y_test.to_numpy()
    m4_cv = pd.read_csv(M4_RESULTS / "final_comparison.csv", index_col=0)["cv_f1_macro_mean"]
    old = tuned_model("Random Forest", with_ratio=False).fit(X, y).predict(X_test)
    tree = tuned_model("Decision Tree", with_ratio=False).fit(X, y).predict(X_test)
    svm = pd.read_csv(M4_RESULTS / "test_predictions.csv")["y_pred"].to_numpy()
    new = forest(**best.best_params_).fit(X, y).predict(X_test)
    rows = [{"modele": "Forêt de M4", "cv_f1": m4_cv["Random Forest (tuned)"], "pred": old},
            {"modele": "Arbre de M4", "cv_f1": m4_cv["Decision Tree (tuned)"], "pred": tree},
            {"modele": "Forêt élargie", "cv_f1": best.best_score_, "pred": new},
            {"modele": "SVM livré", "cv_f1": m4_cv["SVM (tuned)"], "pred": svm}]
    summary = pd.DataFrame([{
        "modele": r["modele"], "cv_f1": r["cv_f1"],
        "test_f1": f1_score(truth, r["pred"], average="macro"),
        "test_accuracy": accuracy_score(truth, r["pred"]),
        **{f"mcnemar_{k}": v for k, v in mcnemar(new == truth, r["pred"] == truth).items()}}
        for r in rows])
    summary.round({"cv_f1": 6, "test_f1": 6, "test_accuracy": 6}).to_csv(
        RESULTS / "forest_extended_best.csv", index=False)
    print(best.best_params_)
    print(summary.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
