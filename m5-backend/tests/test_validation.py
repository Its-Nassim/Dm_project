"""Input validation: required fields, types, ranges, the yr_renovated alias and error collection."""
import math

import pytest
from house_api.validation import ValidationError, to_frame, validate_record
from m3_tools import FEATURE_ORDER, NUMERICAL, prepare_input


def valid(house, **changes):
    return {**house, **changes}


def fields_of(contract, record, **kw):
    with pytest.raises(ValidationError) as info:
        validate_record(record, contract, **kw)
    return info.value.fields


def test_contract_matches_m3_tools(contract):
    """The schema file and M3's constants must never drift apart."""
    assert list(contract.feature_order) == FEATURE_ORDER
    assert list(contract.numerical) == NUMERICAL


def test_valid_payload_keeps_training_order(contract, house):
    result = validate_record(house, contract)
    assert list(result.values) == FEATURE_ORDER
    assert result.values["zipcode"] == "98115"
    assert result.warnings == []
    assert {"id", "date", "lat", "long", "sqft_living15", "sqft_lot15"} <= set(result.ignored)
    assert "yr_renovated" not in result.ignored  # it is used, not ignored


def test_agrees_with_m3_prepare_input(contract, house):
    import pandas as pd
    ours = to_frame([validate_record(house, contract)], contract)
    theirs = prepare_input(pd.DataFrame([{**house, "renovated": 0}]))
    assert ours.equals(theirs.astype(ours.dtypes.to_dict()))


@pytest.mark.parametrize("year, expected", [(0, 0), (2005, 1), ("1999", 1), ("", 0), (None, 0)])
def test_renovated_is_derived_from_yr_renovated(contract, house, year, expected):
    assert validate_record(valid(house, yr_renovated=year), contract).values["renovated"] == expected


def test_explicit_renovated_wins_over_yr_renovated(contract, house):
    record = valid(house, renovated=0, yr_renovated=2010)
    assert validate_record(record, contract).values["renovated"] == 0


@pytest.mark.parametrize("price", [0, -1, "abc", None, "", float("nan"), True])
def test_price_is_required_and_positive(contract, house, price):
    assert "price" in fields_of(contract, valid(house, price=price))


def test_price_accepts_numeric_text(contract, house):
    assert validate_record(valid(house, price="450000"), contract).values["price"] == 450000.0


@pytest.mark.parametrize("zipcode", [98115, "98115", 98115.0, "98115.0", " 98115 "])
def test_zipcode_formats_are_normalised(contract, house, zipcode):
    assert validate_record(valid(house, zipcode=zipcode), contract).values["zipcode"] == "98115"


@pytest.mark.parametrize("zipcode", ["1234", "", None, "abcde", 0, "981155"])
def test_bad_zipcode_is_rejected(contract, house, zipcode):
    assert "zipcode" in fields_of(contract, valid(house, zipcode=zipcode))


def test_unknown_zipcode_is_a_warning_not_an_error(contract, house):
    result = validate_record(valid(house, zipcode="99999"), contract)
    assert any("99999" in w for w in result.warnings)


@pytest.mark.parametrize("name, value, fragment", [
    ("bedrooms", "abc", "number"), ("sqft_living", -5, "negative"), ("waterfront", 2, "0 or 1"),
    ("bedrooms", 2.5, "whole"), ("floors", True, "boolean"), ("grade", float("inf"), "finite")])
def test_invalid_numeric_values(contract, house, name, value, fragment):
    assert fragment in fields_of(contract, valid(house, **{name: value}))[name]


def test_fractional_bathrooms_are_allowed(contract, house):
    assert validate_record(valid(house, bathrooms=2.25), contract).values["bathrooms"] == 2.25


def test_blank_numeric_is_imputed_with_a_warning(contract, house):
    result = validate_record(valid(house, sqft_lot=""), contract)
    assert math.isnan(result.values["sqft_lot"])
    assert any("sqft_lot" in w for w in result.warnings)


def test_out_of_range_value_is_a_warning(contract, house):
    result = validate_record(valid(house, bedrooms=40), contract)
    assert any("bedrooms" in w and "range" in w for w in result.warnings)


def test_every_problem_is_reported_at_once(contract, house):
    fields = fields_of(contract, valid(house, price=-1, bedrooms="x", zipcode="1"))
    assert set(fields) == {"price", "bedrooms", "zipcode"}


def test_missing_keys_are_listed(contract):
    fields = fields_of(contract, {"price": 100000})
    assert set(fields) == set(FEATURE_ORDER) - {"price"}


def test_missing_keys_allowed_for_csv_rows(contract, house):
    row = {k: v for k, v in house.items() if k != "sqft_lot"}
    assert validate_record(row, contract, require_keys=False).warnings


@pytest.mark.parametrize("record", [[1, 2], "text", None, 5])
def test_record_must_be_an_object(contract, record):
    with pytest.raises(ValidationError):
        validate_record(record, contract)


def test_to_frame_orders_columns_and_types(contract, house):
    frame = to_frame([validate_record(house, contract)], contract)
    assert list(frame.columns) == FEATURE_ORDER
    assert frame["zipcode"].iloc[0] == "98115"
