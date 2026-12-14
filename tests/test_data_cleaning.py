"""Tests for the M1 cleaning module in ``Data_Cleaning/src``."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
CLEANING_DIR = ROOT / "Data_Cleaning"
RAW_PATH = CLEANING_DIR / "data" / "raw" / "usa_house_data.csv"
CLEAN_PATH = CLEANING_DIR / "data" / "processed" / "house_clean.csv"


def _load(module_name, relative_path):
    spec = importlib.util.spec_from_file_location(module_name, CLEANING_DIR / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cleaning = _load("m1_cleaning", "src/cleaning.py")
validation = _load("m1_validation", "src/validation.py")


@pytest.fixture(scope="module")
def raw():
    return pd.read_csv(RAW_PATH, dtype={"zipcode": str})


@pytest.fixture(scope="module")
def cleaned(raw):
    return cleaning.clean(raw)


def test_clean_row_and_column_count(cleaned):
    assert cleaned.shape == (21_428, 17)
    assert list(cleaned.columns) == list(validation.CLEANED_COLUMNS)
    assert validation.validate_cleaned_data(cleaned) == []


def test_duplicate_handling(raw, cleaned):
    typed = cleaning.fix_types(raw)
    deduplicated = cleaning.drop_duplicates(typed)

    assert raw.duplicated().sum() == 0
    assert raw["id"].duplicated().sum() == 177
    assert len(deduplicated) == 21_436
    assert deduplicated["id"].is_unique
    latest_sale = typed.groupby("id")["date"].max().sort_index()
    assert deduplicated.set_index("id")["date"].sort_index().equals(latest_sale)

    assert raw.duplicated(subset=[column for column in raw.columns if column != "id"]).sum() == 0
    assert cleaned.duplicated().sum() == 5


def test_impossible_values_are_removed(cleaned):
    assert cleaned["price"].gt(0).all()
    assert cleaned["sqft_living"].gt(0).all()
    assert not ((cleaned["bedrooms"] == 0) & (cleaned["bathrooms"] == 0)).any()

    suspicious_bedrooms = (cleaned["bedrooms"] >= 10) & (
        cleaned["sqft_living"] < 200 * cleaned["bedrooms"]
    )
    assert not suspicious_bedrooms.any()

    without_bedroom = cleaned[cleaned["bedrooms"] == 0]
    without_bathroom = cleaned[cleaned["bathrooms"] == 0]
    assert len(without_bedroom) == 6
    assert len(without_bathroom) == 3
    assert without_bedroom["bathrooms"].gt(0).all()
    assert without_bathroom["bedrooms"].gt(0).all()

    frame = pd.DataFrame(
        {
            "price": [100_000, 100_000, 0, 100_000, 100_000],
            "sqft_living": [1_000, 1_000, 1_000, 0, 1_000],
            "bedrooms": [2, 0, 2, 2, 33],
            "bathrooms": [1, 0, 1, 1, 2],
        }
    )
    result = cleaning.remove_impossible_rows(frame)
    assert len(result) == 1
    assert result.iloc[0].to_dict() == {
        "price": 100_000,
        "sqft_living": 1_000,
        "bedrooms": 2,
        "bathrooms": 1,
    }


def test_committed_file_matches_the_cleaning_module(cleaned):
    saved = pd.read_csv(CLEAN_PATH, dtype={"zipcode": str})
    pd.testing.assert_frame_equal(saved, cleaned, check_dtype=False)
