"""Outils communs aux experiences complementaires.

Ces scripts reutilisent la partition officielle (M3) et le pretraitement partage
``m3_tools`` sans les modifier. Ils ecrivent leurs resultats dans
``experiments/results/``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
M3 = ROOT / "m3-preprocessing"
RESULTS = Path(__file__).resolve().parent / "results"

sys.path.insert(0, str(M3 / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # m3_tools importe pyplot ; aucune fenetre n'est necessaire

from m3_tools import FEATURE_ORDER, RANDOM_STATE, make_model_pipeline  # noqa: E402

# Parametres du modele retenu par M4 (m4-decision-tree/model/model_metadata.json)
FINAL_SVM = {"clf__C": 100, "clf__gamma": 0.01, "clf__kernel": "rbf"}
# Elagage retenu par M4 (m4-decision-tree/results/dt_ccp_alpha.csv)
FINAL_TREE = {"clf__ccp_alpha": 1.342e-4}


def load_split() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Charge la partition officielle 80/20 (zipcode lu comme du texte)."""
    split = M3 / "data" / "split"
    X_train = pd.read_csv(split / "X_train.csv", dtype={"zipcode": str})[FEATURE_ORDER]
    X_test = pd.read_csv(split / "X_test.csv", dtype={"zipcode": str})[FEATURE_ORDER]
    y_train = pd.read_csv(split / "y_train.csv").iloc[:, -1].astype(int)
    y_test = pd.read_csv(split / "y_test.csv").iloc[:, -1].astype(int)
    return X_train, X_test, y_train, y_test


def final_svm(**overrides):
    """Pipeline du SVM final, avec un cache raisonnable pour les calculs paralleles."""
    params = {**FINAL_SVM, "clf__cache_size": 400, **overrides}
    return make_model_pipeline("SVM").set_params(**params)


def final_tree():
    """Pipeline de l'arbre elague."""
    return make_model_pipeline("Decision Tree").set_params(**FINAL_TREE)


__all__ = ["RANDOM_STATE", "RESULTS", "ROOT", "final_svm", "final_tree",
           "load_split", "make_model_pipeline"]
