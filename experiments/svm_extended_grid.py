"""H3 - Existe-t-il un meilleur SVM au-dela de C = 100 ?

La recherche de M4 s'arrete a C = 100, qui est aussi la valeur retenue : l'optimum
peut donc se trouver plus loin. Ce script prolonge la grille avec la meme
validation croisee (cinq plis stratifies, meme graine, F1 macro).

Le meilleur reglage est choisi par validation croisee uniquement. Il est ensuite
evalue une seule fois sur le jeu de test, a titre de comparaison : le modele
exporte par M4 n'est pas remplace.

    python experiments/svm_extended_grid.py
"""
from __future__ import annotations

import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from common import RANDOM_STATE, RESULTS, ROOT, final_svm, load_split

GRID = {"clf__C": [100, 300, 1000, 3000], "clf__gamma": [0.003, 0.01, 0.03]}


def main() -> None:
    X_train, X_test, y_train, y_test = load_split()
    cv = StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)
    search = GridSearchCV(final_svm(), GRID, cv=cv, scoring="f1_macro", n_jobs=4,
                          refit=False, verbose=2)
    search.fit(X_train, y_train)

    res = pd.DataFrame(search.cv_results_)
    table = pd.DataFrame({
        "C": res["param_clf__C"], "gamma": res["param_clf__gamma"],
        "cv_f1_mean": res["mean_test_score"], "cv_f1_std": res["std_test_score"],
        "fit_time_s": res["mean_fit_time"]}).sort_values("cv_f1_mean", ascending=False)
    RESULTS.mkdir(exist_ok=True)
    table.round(5).to_csv(RESULTS / "svm_extended_grid.csv", index=False)
    print(table.round(4).to_string(index=False), flush=True)

    best = final_svm(**search.best_params_).fit(X_train, y_train)
    pred = best.predict(X_test)
    archived = pd.read_csv(ROOT / "m4-decision-tree/results/test_predictions.csv")
    ok_new = pred == y_test.to_numpy()
    ok_old = archived["y_pred"].to_numpy() == archived["y_true"].to_numpy()
    only_new, only_old = int((ok_new & ~ok_old).sum()), int((ok_old & ~ok_new).sum())
    summary = pd.DataFrame([{
        "C": search.best_params_["clf__C"], "gamma": search.best_params_["clf__gamma"],
        "cv_f1_mean": search.best_score_,
        "test_f1": f1_score(y_test, pred, average="macro"),
        "test_accuracy": accuracy_score(y_test, pred),
        "modele_m4_test_f1": f1_score(archived["y_true"], archived["y_pred"], average="macro"),
        "modele_m4_test_accuracy": ok_old.mean(),
        "nouveau_seul_juste": only_new, "m4_seul_juste": only_old,
        "mcnemar_p": binomtest(only_new, only_new + only_old).pvalue}])
    summary.round(6).to_csv(RESULTS / "svm_extended_best.csv", index=False)
    print(summary.round(4).T.to_string())


if __name__ == "__main__":
    main()
