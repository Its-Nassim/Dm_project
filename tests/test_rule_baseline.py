"""La formule de M2 est-elle bien reproduite, sans fuite de données ?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import accuracy_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

import rule_baseline as rb  # noqa: E402


@pytest.fixture(scope="module")
def split():
    return rb.load_split()


def test_rule_fitted_on_every_house_gives_the_m2_classes(split):
    X_train, X_test, y_train, y_test = split
    X = pd.concat([X_train, X_test], ignore_index=True)
    y = pd.concat([y_train, y_test], ignore_index=True)
    assert (rb.PeerRule().fit(X, y).predict(X) == y).all()


def test_medians_do_not_depend_on_the_evaluated_houses(split):
    X_train, X_test, *_ = split
    ratio = rb.PeerRatio().fit(X_train)
    alone = ratio.transform(X_test.head(1))[rb.RATIO].iloc[0]
    expensive_neighbours = X_test.assign(price=X_test["price"].where(X_test.index == X_test.index[0], 9e6))
    assert ratio.transform(expensive_neighbours)[rb.RATIO].iloc[0] == pytest.approx(alone)


def test_ratio_is_proportional_to_the_price(split):
    X_train, X_test, *_ = split
    ratio = rb.PeerRatio().fit(X_train)
    doubled = ratio.transform(X_test.assign(price=2 * X_test["price"]))[rb.RATIO]
    np.testing.assert_allclose(doubled, 2 * ratio.transform(X_test)[rb.RATIO])


def test_unknown_zipcode_falls_back_to_the_general_median(split):
    X_train, X_test, *_ = split
    ratio = rb.PeerRatio().fit(X_train)
    house = X_test.head(1).assign(zipcode="00000")
    expected = house["price"] / house["sqft_living"] / ratio.median_
    assert ratio.transform(house)[rb.RATIO].iloc[0] == pytest.approx(expected.iloc[0])


@pytest.mark.parametrize("name", rb.MODELS)
def test_only_the_added_variable_changes_between_the_two_models(name):
    without, with_ratio = rb.tuned_model(name, False), rb.tuned_model(name, True)
    assert without.named_steps["clf"].get_params() == with_ratio.named_steps["clf"].get_params()
    columns = {step: set(names) for step, _, names in without.named_steps["prep"].transformers}
    extended = {step: set(names) for step, _, names in with_ratio.named_steps["prep"].transformers}
    assert extended["num"] - columns["num"] == {rb.RATIO} and extended["cat"] == columns["cat"]


def test_saved_scores_match_the_rule(split):
    X_train, X_test, y_train, y_test = split
    saved = pd.read_csv(rb.RESULTS / "rule_baseline.csv").iloc[0]
    assert (saved["modele"], saved["protocole"]) == ("Formule seule", "codes postaux connus")
    accuracy = accuracy_score(y_test, rb.PeerRule().fit(X_train, y_train).predict(X_test))
    assert saved["test_accuracy"] == pytest.approx(accuracy, abs=1e-4)
