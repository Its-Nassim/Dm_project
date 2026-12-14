"""Les chiffres affichés doivent être cohérents entre eux."""
import numpy as np
import pytest

from housing import datasets


def test_houses_have_a_class(houses):
    assert len(houses) == 21_428
    assert houses["price_category"].value_counts().sort_index().tolist() == [4076, 12559, 3426, 1367]


@pytest.mark.parametrize("label", list(datasets.MODELS))
def test_confusion_matrix_matches_the_table(label):
    matrix = datasets.load_confusion(label)
    accuracy = datasets.load_comparison().loc[label, "accuracy"]
    assert matrix.sum() == 4286
    assert np.trace(matrix) / matrix.sum() == pytest.approx(accuracy, abs=1e-3)


@pytest.mark.parametrize("label", list(datasets.MODELS))
def test_roc_curves_match_the_table(label):
    auc = datasets.load_roc(label).groupby("classe")["auc"].first()
    assert auc.index.tolist() == [0, 1, 2, 3]
    assert auc.mean() == pytest.approx(datasets.load_comparison().loc[label, "roc_auc_ovr_macro"], abs=1e-3)


def test_rule_comparison_uses_the_published_scores():
    rule, table = datasets.load_rule_comparison(), datasets.load_comparison()
    assert rule.loc["Formule seule", "avec rapport"] == pytest.approx(0.957, abs=1e-3)
    for label in rule.index.drop("Formule seule"):
        assert rule.loc[label, "sans rapport"] == pytest.approx(table.loc[label, "accuracy"], abs=1e-3)


def test_generalisation_covers_the_rule_and_every_model():
    table = datasets.load_generalisation()
    assert set(table.index) == {"Formule seule", *datasets.MODELS}
    assert not table.isna().any().any()
    assert table["Quartier inconnu"].idxmax() == "Forêt aléatoire"


def test_high_probabilities_are_only_reliable_in_known_zipcodes():
    sure = datasets.load_reliability()["exactitude_sup_90"]
    assert sure["codes postaux connus"] > 0.9 > 0.5 > sure["codes postaux inconnus"]


def test_missing_summary_covers_every_raw_column(houses):
    raw = datasets.load_raw()
    summary = datasets.missing_summary(raw, houses)
    assert summary["Colonne"].tolist() == raw.columns.tolist()
    assert summary["Manquantes (brut)"].sum() == 0
