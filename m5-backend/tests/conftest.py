"""Fixtures of the M5 backend tests.

The tests do not need the models exported by ``scripts/export_models.py``: a few small pipelines are
fitted on a slice of the official training split into a temporary directory. The SVM is the real
model deployed by M4.
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "m5-backend", ROOT / "m3-preprocessing" / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from house_api import create_app  # noqa: E402
from house_api.config import Settings  # noqa: E402
from house_api.contract import Contract  # noqa: E402
from m3_tools import FEATURE_ORDER, make_model_pipeline  # noqa: E402

SPLIT = ROOT / "m3-preprocessing" / "data" / "split"
SMALL_MODELS = {"zero_r": "Zero-R", "knn": "KNN", "decision_tree": "Decision Tree",
                "naive_bayes": "GaussianNB"}  # random_forest is left out on purpose: "unavailable"


@pytest.fixture(scope="session")
def split():
    X_test = pd.read_csv(SPLIT / "X_test.csv", index_col=0, dtype={"zipcode": str})[FEATURE_ORDER]
    y_test = pd.read_csv(SPLIT / "y_test.csv", index_col=0).squeeze("columns").astype(int)
    X_train = pd.read_csv(SPLIT / "X_train.csv", index_col=0, dtype={"zipcode": str})[FEATURE_ORDER]
    y_train = pd.read_csv(SPLIT / "y_train.csv", index_col=0).squeeze("columns").astype(int)
    return X_train, y_train, X_test, y_test


@pytest.fixture(scope="session")
def models_dir(tmp_path_factory, split):
    X_train, y_train, _, _ = split
    directory = tmp_path_factory.mktemp("models")
    for key, zoo_name in SMALL_MODELS.items():
        pipeline = make_model_pipeline(zoo_name)
        pipeline.fit(X_train.head(3000), y_train.head(3000))
        joblib.dump(pipeline, directory / f"{key}.joblib")
    return directory


@pytest.fixture(scope="session")
def settings(models_dir, tmp_path_factory):
    return Settings(models_dir=models_dir, results_dir=tmp_path_factory.mktemp("results"),
                    frontend_dist=ROOT / "no-frontend-build")


@pytest.fixture(scope="session")
def contract(settings):
    return Contract.load(settings.schema_path)


@pytest.fixture(scope="session")
def app(settings):
    return create_app(settings)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def house():
    """A valid payload shaped like the one the website sends (yr_renovated, numeric zipcode, extras)."""
    return {"id": "", "date": "", "price": 450000, "bedrooms": 3, "bathrooms": 2.5, "sqft_living": 1900,
            "sqft_lot": 7000, "floors": 2, "waterfront": 0, "view": 0, "condition": 3, "grade": 7,
            "sqft_above": 1900, "sqft_basement": 0, "yr_built": 1990, "yr_renovated": 0,
            "zipcode": 98115, "lat": 47.7, "long": -122.3, "sqft_living15": 1800, "sqft_lot15": 7000}
