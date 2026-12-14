"""The model registry: loading once, availability, prediction shape and reproducibility."""
import joblib
import numpy as np
import pytest
import sklearn
from house_api.config import Settings
from house_api.registry import MODEL_SPECS, ModelRegistry, ModelUnavailable, UnknownModel
from sklearn.metrics import accuracy_score


@pytest.fixture(scope="module")
def registry(settings, contract):
    return ModelRegistry(settings, contract.class_ids)


def test_six_model_families_are_declared():
    assert [s.key for s in MODEL_SPECS] == ["zero_r", "knn", "decision_tree", "random_forest",
                                            "naive_bayes", "svm"]


def test_available_and_missing_models(registry):
    assert set(registry.available_keys()) == {"zero_r", "knn", "decision_tree", "naive_bayes", "svm"}
    assert "export_models.py" in registry.models["random_forest"].error


def test_svm_is_the_deployed_m4_model(registry, settings):
    assert registry.models["svm"].path == settings.deployed_model
    assert registry.default_key == "svm"


def test_unknown_and_unavailable_models(registry):
    with pytest.raises(UnknownModel):
        registry.get("transformer")
    with pytest.raises(ModelUnavailable):
        registry.get("random_forest")


def test_predict_returns_normalised_probabilities(registry, split):
    _, _, X_test, _ = split
    for key in registry.available_keys():
        predicted, proba = registry.predict(X_test.head(25), key)
        assert predicted.shape == (25,) and proba.shape == (25, 4)
        assert np.allclose(proba.sum(axis=1), 1.0)
        assert set(predicted) <= {0, 1, 2, 3}


def test_deployed_svm_reproduces_m4_accuracy(registry, split):
    _, _, X_test, y_test = split
    predicted, _ = registry.predict(X_test.head(400), "svm")
    assert accuracy_score(y_test.head(400), predicted) > 0.80  # M4 reports 0.852 on the full test set


def test_metrics_come_from_the_m4_comparison_table(registry):
    assert registry.metrics_for("svm")["f1_macro"] == pytest.approx(0.8095, abs=1e-3)
    assert registry.metrics_for("zero_r")["accuracy"] == pytest.approx(0.5861, abs=1e-3)


def test_feature_importance_is_aggregated_per_original_feature(registry):
    importance = registry.feature_importance("decision_tree")
    assert "zipcode" in importance and not any(k.startswith("zipcode_") for k in importance)
    assert sum(importance.values()) == pytest.approx(1.0)
    assert registry.feature_importance("svm") is None


def test_no_version_mismatch_warning(registry):
    assert registry.version_warnings() == []


def test_corrupted_file_is_reported_not_fatal(tmp_path, contract):
    (tmp_path / "knn.joblib").write_bytes(b"not a joblib file")
    joblib.dump({"not": "a model"}, tmp_path / "zero_r.joblib")
    settings = Settings(models_dir=tmp_path, deployed_model=tmp_path / "absent.joblib")
    registry = ModelRegistry(settings, contract.class_ids)
    assert registry.available_keys() == []
    assert "could not load" in registry.models["knn"].error
    assert "not a fitted estimator" in registry.models["zero_r"].error


def test_version_mismatch_is_flagged(tmp_path, settings, contract):
    (tmp_path / "manifest.json").write_text('{"zero_r": {"sklearn_version": "0.0.1"}}')
    joblib.dump(joblib.load(settings.models_dir / "zero_r.joblib"), tmp_path / "zero_r.joblib")
    registry = ModelRegistry(Settings(models_dir=tmp_path, deployed_model=tmp_path / "x"), contract.class_ids)
    assert any("0.0.1" in w and sklearn.__version__ in w for w in registry.version_warnings())
