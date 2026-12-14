"""Courbes ROC des six familles, sur les 4 286 logements de test.

M4 a archivé les probabilités du SVM livré, mais pas celles des autres modèles. Ils sont donc
réajustés ici avec les réglages de M4. Leur matrice de confusion doit être identique à celle que
M4 a archivée : sinon, le script s'arrête.

    python experiments/roc_all_models.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve

from common import RESULTS, load_split, make_model_pipeline
from rule_baseline import M4_RESULTS, tuned_model

POINTS = 150  # points conservés par courbe
CLASSES = range(4)
SVM = "SVM (RBF)"
# Modèle affiché : nom dans M3 et matrice de confusion archivée par M4
REFITTED = {"Arbre de décision": ("Decision Tree", "cm_Decision_Tree_tuned.csv"),
            "Forêt aléatoire": ("Random Forest", "cm_random_forest_tuned.csv"),
            "K-NN": ("KNN", "cm_knn_tuned.csv"),
            "Bayes gaussien": ("GaussianNB", "cm_gaussiannb_tuned.csv"),
            "Zero-R": ("Zero-R", "cm_default_zero_r.csv")}


def probabilities() -> tuple[pd.Series, dict[str, np.ndarray]]:
    """Vraies classes et probabilités de chaque modèle sur le jeu de test."""
    X, X_test, y, y_test = load_split()
    archived = pd.read_csv(M4_RESULTS / "test_predictions.csv")
    scores = {SVM: archived[[f"proba_{c}" for c in CLASSES]].to_numpy()}
    for label, (name, matrix) in REFITTED.items():
        model = make_model_pipeline(name) if name == "Zero-R" else tuned_model(name, with_ratio=False)
        model.fit(X, y)
        expected = pd.read_csv(M4_RESULTS / matrix, index_col=0).to_numpy()
        if not np.array_equal(confusion_matrix(y_test, model.predict(X_test)), expected):
            raise ValueError(f"{label} : résultats différents de ceux de M4")
        scores[label] = model.predict_proba(X_test)
    return y_test, scores


def main() -> None:
    y_test, scores = probabilities()
    curves = []
    for label, proba in scores.items():
        for c in CLASSES:
            fpr, tpr, _ = roc_curve(y_test == c, proba[:, c])
            keep = np.unique(np.linspace(0, len(fpr) - 1, POINTS).astype(int))
            curves.append(pd.DataFrame({"modele": label, "classe": c,
                                        "auc": roc_auc_score(y_test == c, proba[:, c]),
                                        "fpr": fpr[keep], "tpr": tpr[keep]}))
    table = pd.concat(curves)
    table.round({"auc": 8, "fpr": 5, "tpr": 5}).to_csv(RESULTS / "roc_curves.csv", index=False)
    auc = table.groupby(["modele", "classe"], sort=False)["auc"].first().unstack()
    print(auc.assign(moyenne=auc.mean(axis=1)).round(3).to_string())


if __name__ == "__main__":
    main()
