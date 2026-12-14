"""Lecture des données et des résultats affichés par l'application."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (CLEAN_CSV, EXAMPLES_CSV, EXTRA_RESULTS, LABELED_CSV, M4_RESULTS,
                     RAW_CSV, TEST_CSV)

# Modèles du tableau final : libellé, ligne de final_comparison.csv, matrice de confusion
MODELS = {
    "SVM (RBF)": ("SVM (tuned)", "cm_svm_final.csv"),
    "Arbre de décision": ("Decision Tree (tuned)", "cm_Decision_Tree_tuned.csv"),
    "Forêt aléatoire": ("Random Forest (tuned)", "cm_random_forest_tuned.csv"),
    "K-NN": ("KNN (tuned)", "cm_knn_tuned.csv"),
    "Bayes gaussien": ("GaussianNB (tuned)", "cm_gaussiannb_tuned.csv"),
    "Zero-R": ("Zero-R", "cm_default_zero_r.csv"),
}


def load_raw() -> pd.DataFrame:
    return pd.read_csv(RAW_CSV, dtype={"zipcode": str})


def load_houses() -> pd.DataFrame:
    """Logements nettoyés (M1) avec leur classe de prix (M2)."""
    clean = pd.read_csv(CLEAN_CSV, dtype={"zipcode": str})
    labels = pd.read_csv(LABELED_CSV, usecols=["price", "price_category"])
    if not np.array_equal(clean["price"].to_numpy(), labels["price"].to_numpy()):
        raise ValueError("house_clean.csv et house_labeled.csv ne sont pas alignés")
    return clean.assign(price_category=labels["price_category"])


def load_examples() -> pd.DataFrame:
    return pd.read_csv(EXAMPLES_CSV, dtype={"zipcode": str})


def missing_summary(raw: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    """Valeurs manquantes et modalités par colonne, avant et après nettoyage."""
    return pd.DataFrame({
        "Colonne": raw.columns,
        "Manquantes (brut)": raw.isna().sum().to_numpy(),
        "Manquantes (nettoyé)": [int(clean[c].isna().sum()) if c in clean else None
                                 for c in raw.columns],
        "Valeurs distinctes (brut)": raw.nunique().to_numpy(),
        "Conservée": ["oui" if c in clean else "non" for c in raw.columns],
    })


def load_comparison() -> pd.DataFrame:
    table = pd.read_csv(M4_RESULTS / "final_comparison.csv", index_col=0)
    rows = {label: table.loc[key] for label, (key, _) in MODELS.items()}
    return pd.DataFrame(rows).T.rename_axis("Modèle")


def load_confusion(label: str) -> np.ndarray:
    return pd.read_csv(M4_RESULTS / MODELS[label][1], index_col=0).to_numpy()


def load_test_predictions() -> pd.DataFrame:
    return pd.read_csv(M4_RESULTS / "test_predictions.csv")


def load_test_houses() -> pd.DataFrame:
    """Logements de test (M3) avec leur vraie classe et la réponse archivée du SVM (M4)."""
    houses = pd.read_csv(TEST_CSV, index_col=0, dtype={"zipcode": str})
    answers = load_test_predictions()
    if len(houses) != len(answers):
        raise ValueError("X_test.csv et test_predictions.csv ne sont pas alignés")
    return houses.reset_index(drop=True).join(answers[["y_true", "y_pred"]])


def load_generalisation() -> pd.DataFrame | None:
    """Résultats de experiments/grouped_zipcode_cv.py, s'ils existent."""
    path = EXTRA_RESULTS / "grouped_zipcode_summary.csv"
    return pd.read_csv(path) if path.exists() else None
