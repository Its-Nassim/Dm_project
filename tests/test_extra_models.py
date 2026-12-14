"""Recherche élargie de la forêt et fiabilité des probabilités du SVM."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

import forest_extended_search as fs  # noqa: E402
import probability_reliability as pr  # noqa: E402

RESULTS = ROOT / "experiments" / "results"


def test_mcnemar_counts_only_the_disagreements():
    a = np.array([True, True, False, False, True])
    b = np.array([True, False, True, False, False])
    result = fs.mcnemar(a, b)
    assert (result["seul_juste"], result["autre_seul_juste"]) == (2, 1)
    assert fs.mcnemar(a, a)["p"] == 1


def test_published_forest_is_the_best_of_every_setting():
    draws = pd.read_csv(RESULTS / "forest_extended_search.csv")
    best = pd.read_csv(RESULTS / "forest_extended_best.csv").set_index("modele")
    assert draws["etape"].value_counts().to_dict() == {"tirage": fs.DRAWS, "grille ciblée": 8}
    assert draws["cv_f1_mean"].max() == pytest.approx(best.loc["Forêt élargie", "cv_f1"], abs=1e-4)


def test_reference_scores_are_those_of_m4():
    best = pd.read_csv(RESULTS / "forest_extended_best.csv").set_index("modele")
    table = pd.read_csv(fs.M4_RESULTS / "final_comparison.csv", index_col=0)
    names = {"Forêt de M4": "Random Forest (tuned)", "Arbre de M4": "Decision Tree (tuned)", "SVM livré": "SVM (tuned)"}
    for label, row in names.items():
        assert best.loc[label, "test_f1"] == pytest.approx(table.loc[row, "f1_macro"], abs=1e-3)


def test_perfectly_calibrated_probabilities_have_no_error():
    # 100 logements annoncés à 80 %, dont 80 sont bien classés
    proba = np.tile([0.8, 0.1, 0.05, 0.05], (100, 1))
    truth = np.array([0] * 80 + [1] * 20)
    assert pr.calibration_error(pr.bands(proba, truth)) == pytest.approx(0)
    overconfident = np.tile([0.95, 0.03, 0.01, 0.01], (100, 1))
    assert pr.calibration_error(pr.bands(overconfident, truth)) == pytest.approx(0.15)


def test_band_limits_include_their_upper_value():
    proba = np.array([[0.9, 0.1, 0, 0], [0.91, 0.09, 0, 0], [1, 0, 0, 0], [0.25] * 4])
    table = pr.bands(proba, np.zeros(4, dtype=int))
    assert table[["de", "a", "n"]].to_numpy().tolist() == [[0.25, 0.5, 1], [0.8, 0.9, 1], [0.9, 1.0, 2]]


def test_published_reliability_matches_the_archived_probabilities():
    summary = pd.read_csv(RESULTS / "probability_summary.csv").set_index("protocole")
    fresh = pr.summarise(*pr.known_zipcodes())
    for key, value in fresh.items():
        assert summary.loc[pr.KNOWN, key] == pytest.approx(value, abs=1e-4)
    assert summary.loc[pr.UNKNOWN, "n"] == 17_142
