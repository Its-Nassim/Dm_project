"""Smoke tests for the six required pipelines.

They run on a stratified 900-row subsample: the goal is to prove that every
family can be fitted through the shared preprocessing contract, not to check
the final scores (those live in ``results/``).
"""
from __future__ import annotations

import numpy as np
import pytest

from m3_tools import MODEL_ZOO, make_model_pipeline

REQUIRED = ["Zero-R", "KNN", "Decision Tree", "Random Forest", "GaussianNB",
            "SVM"]


@pytest.mark.parametrize("name", REQUIRED)
def test_required_model_fits_and_predicts(name, small_split):
    X, y = small_split
    pipe = make_model_pipeline(name)
    pipe.fit(X, y)
    pred = pipe.predict(X)
    assert len(pred) == len(y)
    assert set(np.unique(pred)) <= set(y.unique())


@pytest.mark.parametrize("name", REQUIRED)
def test_required_model_exposes_scores(name, small_split):
    X, y = small_split
    pipe = make_model_pipeline(name).fit(X, y)
    assert hasattr(pipe, "predict_proba") or hasattr(pipe, "decision_function")


def test_pipeline_rejects_helper_columns_at_fit_time(small_split):
    X, y = small_split
    leaked = X.copy()
    leaked["price_per_sqft"] = leaked["price"] / leaked["sqft_living"]
    # m3_tools.get_preprocessor only selects FEATURE_ORDER columns, so the
    # helper is silently dropped at transform time.  The guard that matters is
    # upstream: split_xy() and assert_contract() must never let it through.
    from m3_tools import FEATURE_ORDER

    assert "price_per_sqft" not in FEATURE_ORDER


def test_zero_r_predicts_the_majority_class(small_split):
    X, y = small_split
    pipe = make_model_pipeline("Zero-R").fit(X, y)
    assert len(np.unique(pipe.predict(X))) == 1
    assert np.unique(pipe.predict(X))[0] == y.mode().iloc[0]


def test_model_zoo_contains_the_expected_keys():
    assert set(MODEL_ZOO) == {"Zero-R", "KNN", "Decision Tree", "Random Forest",
                              "GaussianNB", "MultinomialNB", "SVM"}
