"""Data-contract tests: the target helpers must never reach the model.

These tests are the executable version of ``docs/benchmark_protocol.md``.
If someone adds ``price_per_sqft`` or ``peer_median`` to the feature list, the
suite fails before any model is trained.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from m3_tools import (FEATURE_ORDER, HELPER_COLUMNS, LABELS, TARGET,
                      prepare_input)


def test_feature_order_is_exactly_the_15_contract_columns():
    assert FEATURE_ORDER == [
        "price", "bedrooms", "bathrooms", "sqft_living", "sqft_lot",
        "floors", "waterfront", "view", "condition", "grade", "sqft_above",
        "sqft_basement", "yr_built", "zipcode", "renovated",
    ]
    assert "price" in FEATURE_ORDER
    assert set(HELPER_COLUMNS) == {
        "price_per_sqft", "size_bucket", "peer_median", "peer_level", "ratio",
    }


def test_no_helper_column_leaks_into_the_official_split(split):
    _, X_train, X_test, y_train, y_test = split
    for X in (X_train, X_test):
        assert list(X.columns) == FEATURE_ORDER
        assert not set(HELPER_COLUMNS) & set(X.columns)
        assert TARGET not in X.columns


def test_split_is_the_official_stratified_80_20(split):
    _, X_train, X_test, y_train, y_test = split
    assert (len(X_train), len(X_test)) == (17142, 4286)
    assert set(y_train.unique()) == set(LABELS)
    # Stratification keeps the class proportions within 0.5 percentage point.
    train_share = y_train.value_counts(normalize=True).sort_index()
    test_share = y_test.value_counts(normalize=True).sort_index()
    assert np.allclose(train_share, test_share, atol=0.005)


def test_price_is_present_and_strictly_positive(split):
    _, X_train, X_test, _, _ = split
    for X in (X_train, X_test):
        assert X["price"].notna().all()
        assert (X["price"] > 0).all()


def test_zipcode_is_read_as_text(split):
    _, X_train, _, _, _ = split
    assert not pd.api.types.is_numeric_dtype(X_train["zipcode"])
    assert X_train["zipcode"].str.len().between(4, 5).all()


def test_prepare_input_reorders_and_coerces_types():
    raw = pd.DataFrame([{
        "renovated": 0, "zipcode": 98115, "price": 450000, "bedrooms": 3,
        "bathrooms": 2.0, "sqft_living": 1800, "sqft_lot": 5000, "floors": 1.0,
        "waterfront": 0, "view": 0, "condition": 3, "grade": 7,
        "sqft_above": 1800, "sqft_basement": 0, "yr_built": 1960,
    }])
    out = prepare_input(raw)
    assert list(out.columns) == FEATURE_ORDER
    assert out.loc[0, "zipcode"] == "98115"
    assert out.loc[0, "price"] == 450000


@pytest.mark.parametrize(
    "column,value,message",
    [
        ("price", 0, "price"),
        ("price", -10, "price"),
        ("price", None, "price"),
        ("price", "abc", "price"),
        ("zipcode", "", "zipcode"),
        ("bedrooms", "abc", "bedrooms"),
    ],
)
def test_prepare_input_rejects_invalid_values(column, value, message):
    row = {
        "price": 450000, "bedrooms": 3, "bathrooms": 2.0, "sqft_living": 1800,
        "sqft_lot": 5000, "floors": 1.0, "waterfront": 0, "view": 0,
        "condition": 3, "grade": 7, "sqft_above": 1800, "sqft_basement": 0,
        "yr_built": 1960, "zipcode": "98115", "renovated": 0,
    }
    row[column] = value
    with pytest.raises(ValueError, match=message):
        prepare_input(pd.DataFrame([row]))


def test_prepare_input_reports_missing_columns():
    with pytest.raises(ValueError, match="Colonnes manquantes"):
        prepare_input(pd.DataFrame([{"price": 450000}]))
