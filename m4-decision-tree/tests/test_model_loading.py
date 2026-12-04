"""Deployment tests for the exported pipeline.

The model is loaded **from disk in a fresh process** by
``scripts/run_experiments.py --stage final``; here we check the same contract
in-process: one raw row, a batch, an unseen zipcode and several invalid
inputs.  These tests are what M5 can run before wiring the Flask app.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from m3_tools import FEATURE_ORDER, LABELS, prepare_input

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "m4-decision-tree" / "model" / "house_model.joblib"
META_PATH = ROOT / "m4-decision-tree" / "model" / "model_metadata.json"

HOUSE = {
    "zipcode": "98115", "price": 450000, "bedrooms": 3, "bathrooms": 2.0,
    "sqft_living": 1800, "sqft_lot": 5000, "floors": 1.0, "waterfront": 0,
    "view": 0, "condition": 3, "grade": 7, "sqft_above": 1800,
    "sqft_basement": 0, "yr_built": 1960, "renovated": 0,
}


@pytest.fixture(scope="module")
def model():
    if not MODEL_PATH.exists():
        pytest.fail("model/house_model.joblib is missing: run "
                    "`python scripts/run_experiments.py --stage final`")
    return joblib.load(MODEL_PATH)


def test_metadata_matches_the_artifact(model):
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    assert meta["feature_order"] == FEATURE_ORDER
    assert meta["artifact"].endswith("house_model.joblib")
    assert meta["classes"] == [0, 1, 2, 3]
    assert meta["random_state"] == 42
    assert meta["predict_proba"] is True


def test_single_row_prediction_and_probabilities(model):
    row = prepare_input(pd.DataFrame([HOUSE]))
    pred = int(model.predict(row)[0])
    assert pred in LABELS
    proba = model.predict_proba(row)[0]
    assert proba.shape == (4,)
    assert np.isclose(proba.sum(), 1.0, atol=1e-6)
    assert np.isclose(proba[pred], proba.max())


def test_batch_prediction_is_stable(model):
    rows = prepare_input(pd.DataFrame([HOUSE, HOUSE, HOUSE]))
    preds = model.predict(rows)
    assert len(preds) == 3
    assert len(set(preds)) == 1


def test_unknown_zipcode_is_handled(model):
    house = dict(HOUSE)
    house["zipcode"] = "99999"
    row = prepare_input(pd.DataFrame([house]))
    pred = int(model.predict(row)[0])
    assert pred in LABELS
    assert model.predict_proba(row)[0].shape == (4,)


def test_price_changes_the_prediction_monotonically(model):
    low = prepare_input(pd.DataFrame([{**HOUSE, "price": 150000}]))
    high = prepare_input(pd.DataFrame([{**HOUSE, "price": 1200000}]))
    assert int(model.predict(low)[0]) < int(model.predict(high)[0])


@pytest.mark.parametrize("bad_price", [0, -1, None, "abc"])
def test_invalid_price_is_rejected(model, bad_price):
    house = dict(HOUSE)
    house["price"] = bad_price
    with pytest.raises(ValueError, match="price"):
        prepare_input(pd.DataFrame([house]))
