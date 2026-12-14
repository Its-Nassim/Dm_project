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


def test_missing_summary_covers_every_raw_column(houses):
    raw = datasets.load_raw()
    summary = datasets.missing_summary(raw, houses)
    assert summary["Colonne"].tolist() == raw.columns.tolist()
    assert summary["Manquantes (brut)"].sum() == 0
