"""E16 - Peut-on croire les probabilités affichées par le SVM ?

Une probabilité est fiable si, parmi les logements jugés « sûrs à 80 % », le modèle a raison
environ 8 fois sur 10. Deux situations sont comparées :

- quartiers connus : probabilités archivées par M4 sur le jeu de test ;
- quartiers inconnus : le même SVM, réajusté sur cinq plis de codes postaux du jeu
  d'apprentissage. Chaque code postal est jugé sans avoir été vu.

    python experiments/probability_reliability.py
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, cross_val_predict

from common import RESULTS, final_svm, load_split
from rule_baseline import M4_RESULTS

KNOWN, UNKNOWN = "codes postaux connus", "codes postaux inconnus"
EDGES = np.array([0.25, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])  # avec quatre classes, le maximum vaut au moins 0,25


def bands(proba: np.ndarray, truth: np.ndarray) -> pd.DataFrame:
    """Par tranche de probabilité : part annoncée et part réelle de bonnes réponses."""
    confidence, correct = proba.max(axis=1), proba.argmax(axis=1) == truth
    band = np.clip(np.searchsorted(EDGES, confidence, side="left") - 1, 0, len(EDGES) - 2)
    table = (pd.DataFrame({"tranche": band, "annonce": confidence, "reel": correct})
             .groupby("tranche").agg(n=("reel", "size"), annonce=("annonce", "mean"), reel=("reel", "mean")))
    table.insert(0, "de", EDGES[table.index])
    table.insert(1, "a", EDGES[table.index + 1])
    return table.reset_index(drop=True)


def calibration_error(table: pd.DataFrame) -> float:
    """Écart moyen entre part annoncée et part réelle, pondéré par l'effectif (ECE)."""
    return float(np.average((table["annonce"] - table["reel"]).abs(), weights=table["n"]))


def summarise(proba: np.ndarray, truth: np.ndarray) -> dict:
    confidence, correct = proba.max(axis=1), proba.argmax(axis=1) == truth
    sure = confidence > 0.9
    return {"n": len(truth), "exactitude": correct.mean(), "probabilite_moyenne": confidence.mean(),
            "ece": calibration_error(bands(proba, truth)),
            "brier": float(((proba - np.eye(4)[truth]) ** 2).sum(axis=1).mean()),
            "part_sup_90": sure.mean(), "exactitude_sup_90": correct[sure].mean()}


def known_zipcodes() -> tuple[np.ndarray, np.ndarray]:
    archived = pd.read_csv(M4_RESULTS / "test_predictions.csv")
    return archived[[f"proba_{c}" for c in range(4)]].to_numpy(), archived["y_true"].to_numpy()


def unknown_zipcodes() -> tuple[np.ndarray, np.ndarray]:
    X, _, y, _ = load_split()
    proba = cross_val_predict(final_svm(clf__probability=True), X, y, groups=X["zipcode"],
                              cv=GroupKFold(5), method="predict_proba", n_jobs=5)
    return proba, y.to_numpy()


def main() -> None:
    warnings.filterwarnings("ignore", category=FutureWarning)
    results = {KNOWN: known_zipcodes(), UNKNOWN: unknown_zipcodes()}
    table = pd.concat([bands(*data).assign(protocole=name) for name, data in results.items()])
    table = table[["protocole", "de", "a", "n", "annonce", "reel"]]
    summary = pd.DataFrame([{"protocole": name, **summarise(*data)} for name, data in results.items()])
    table.round(5).to_csv(RESULTS / "probability_bands.csv", index=False)
    summary.round(5).to_csv(RESULTS / "probability_summary.csv", index=False)
    print(table.round(3).to_string(index=False))
    print(summary.round(3).T.to_string())


if __name__ == "__main__":
    main()
