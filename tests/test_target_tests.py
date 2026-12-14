"""Les tests statistiques sur la cible sont-ils corrects et cohérents avec leurs fichiers ?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

import target_tests as tt  # noqa: E402


@pytest.fixture(scope="module")
def labeled():
    return tt.load_houses()


@pytest.fixture(scope="module")
def table(labeled):
    return tt.association_table(labeled)


@pytest.fixture(scope="module")
def zipcodes(labeled):
    return tt.renovation_by_zipcode(labeled)


def test_holm_matches_a_hand_computed_example():
    # 3 x 0,01 ; 2 x 0,03 ; puis 0,04 relevé à la valeur précédente
    assert tt.holm([0.04, 0.01, 0.03]) == pytest.approx([0.06, 0.03, 0.06])


def test_benjamini_hochberg_matches_a_hand_computed_example():
    # 3/1 x 0,01 ; 3/2 x 0,03 = 0,045 ramené à 0,04 ; 3/3 x 0,04
    assert tt.benjamini_hochberg([0.04, 0.01, 0.03]) == pytest.approx([0.04, 0.03, 0.04])


def test_corrections_only_make_the_result_more_cautious(zipcodes):
    assert (zipcodes["p"] <= zipcodes["p_bh"] + 1e-12).all()
    assert (zipcodes["p_bh"] <= zipcodes["p_holm"] + 1e-12).all()


def test_variables_of_the_rule_are_left_out():
    tested = {**tt.YES_NO, **tt.ORDERED, **tt.CONTINUOUS}
    assert len(tested) == 11
    assert not {"price", "sqft_living", "sqft_above", "zipcode"} & set(tested)


def test_chi2_assumption_holds(table):
    expected = table.loc[table["test"] == "Khi-deux", "attendu_min"]
    assert len(expected) == 3 and (expected >= 5).all()


def test_cramer_v_is_zero_without_association_and_one_when_identical():
    independent = pd.DataFrame({"x": [0, 0, 1, 1] * 50, "price_category": [0, 1, 0, 1] * 50})
    identical = pd.DataFrame({"x": [0, 1, 2] * 50, "price_category": [0, 1, 2] * 50})
    assert tt.chi2_test(independent, "x")["effet"] == pytest.approx(0)
    assert tt.chi2_test(identical, "x")["effet"] == pytest.approx(1)


def test_adjusted_residuals_cancel_out_between_the_two_answers(labeled):
    residuals = tt.adjusted_residuals(labeled, "waterfront")
    assert residuals.loc["Oui"].to_numpy() == pytest.approx(-residuals.loc["Non"].to_numpy())


def test_shuffled_classes_give_no_discovery(labeled):
    rng = np.random.default_rng(42)
    shuffled = labeled.assign(price_category=rng.permutation(labeled["price_category"]))
    assert (tt.association_table(shuffled)["p_holm"] > tt.ALPHA).all()
    assert (tt.renovation_by_zipcode(shuffled)["p_holm"] > tt.ALPHA).all()


def test_saved_results_are_up_to_date(table, zipcodes):
    saved = pd.read_csv(tt.RESULTS / "target_association.csv", index_col="variable")
    pd.testing.assert_frame_equal(saved, table, rtol=1e-4, check_dtype=False)
    saved = pd.read_csv(tt.RESULTS / "renovation_by_zipcode.csv", dtype={"zipcode": str})
    pd.testing.assert_frame_equal(saved, zipcodes, rtol=1e-4, check_dtype=False)
