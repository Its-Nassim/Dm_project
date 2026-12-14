"""The six trained models, loaded once when the server starts.

M4 benchmarked six families. Each one is a complete scikit-learn Pipeline (preprocessing + estimator)
saved with joblib, so the backend never refits anything. The SVM is the model deployed by M4
(``m4-decision-tree/model/house_model.joblib``); the other five are written to ``m5-backend/models``
by ``scripts/export_models.py``. A model whose file is absent is reported as unavailable instead of
stopping the server.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from .config import Settings

logger = logging.getLogger("house_api.registry")


class UnknownModel(KeyError):
    """The requested model key is not one of the six."""


class ModelUnavailable(RuntimeError):
    """The model exists in the project but its file could not be loaded."""


@dataclass(frozen=True)
class ModelSpec:
    key: str
    label: str
    filename: str
    metrics_name: str  # row label in m4-decision-tree/results/final_comparison.csv


MODEL_SPECS: tuple[ModelSpec, ...] = (
    ModelSpec("zero_r", "Zero-R (baseline)", "zero_r.joblib", "Zero-R"),
    ModelSpec("knn", "K-Nearest Neighbors", "knn.joblib", "KNN (tuned)"),
    ModelSpec("decision_tree", "Decision Tree (pruned)", "decision_tree.joblib", "Decision Tree (tuned)"),
    ModelSpec("random_forest", "Random Forest", "random_forest.joblib", "Random Forest (tuned)"),
    ModelSpec("naive_bayes", "Gaussian Naive Bayes", "naive_bayes.joblib", "GaussianNB (tuned)"),
    ModelSpec("svm", "Support Vector Machine (RBF)", "svm.joblib", "SVM (tuned)"),
)


@dataclass
class LoadedModel:
    spec: ModelSpec
    pipeline: object | None = None
    path: Path | None = None
    error: str | None = None
    trained_sklearn_version: str | None = None
    _importance: dict | None = field(default=None, repr=False)

    @property
    def available(self) -> bool:
        return self.pipeline is not None


class ModelRegistry:
    """Holds the six pipelines and runs predictions on already validated frames."""

    def __init__(self, settings: Settings, class_ids: list[int]):
        self.settings = settings
        self.class_ids = class_ids
        self.models: dict[str, LoadedModel] = {}
        self.deployed_metadata = self._read_json(settings.metadata_path)
        self._comparison = self._read_comparison(settings.comparison_csv)
        self.load_all()

    # ------------------------------------------------------------------ loading
    @staticmethod
    def _read_json(path: Path) -> dict:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _read_comparison(path: Path) -> dict[str, dict]:
        try:
            table = pd.read_csv(path, index_col=0)
        except (OSError, ValueError):
            return {}
        return {str(name): {k: (None if pd.isna(v) else float(v)) for k, v in row.items()}
                for name, row in table.iterrows()}

    def _candidate_paths(self, spec: ModelSpec) -> list[Path]:
        paths = [self.settings.models_dir / spec.filename]
        if spec.key == "svm":  # the model M4 deployed
            paths.append(self.settings.deployed_model)
        return paths

    def load_all(self) -> None:
        for spec in MODEL_SPECS:
            self.models[spec.key] = self._load_one(spec)
        loaded = [k for k, m in self.models.items() if m.available]
        logger.info("Models loaded once at startup: %s (unavailable: %s)", loaded or "none",
                    [k for k in self.models if k not in loaded] or "none")

    def _load_one(self, spec: ModelSpec) -> LoadedModel:
        for path in self._candidate_paths(spec):
            if not path.exists():
                continue
            try:
                pipeline = joblib.load(path)
            except Exception as exc:  # corrupted file, incompatible scikit-learn, ...
                logger.error("Could not load %s from %s: %s", spec.key, path, exc)
                return LoadedModel(spec, path=path, error=f"could not load {path.name}: {exc}")
            if not hasattr(pipeline, "predict"):
                return LoadedModel(spec, path=path, error=f"{path.name} is not a fitted estimator")
            return LoadedModel(spec, pipeline=pipeline, path=path,
                               trained_sklearn_version=self._trained_version(spec, path))
        return LoadedModel(spec, error=("model file not found; run "
                                        "`python m5-backend/scripts/export_models.py`"))

    def _trained_version(self, spec: ModelSpec, path: Path) -> str | None:
        manifest = self._read_json(self.settings.models_dir / "manifest.json")
        if spec.key in manifest:
            return manifest[spec.key].get("sklearn_version")
        if path == self.settings.deployed_model:
            return self.deployed_metadata.get("sklearn_version")
        return None

    # ------------------------------------------------------------------ access
    @property
    def default_key(self) -> str:
        return self.settings.default_model if self.settings.default_model in self.models else "svm"

    def get(self, key: str | None = None) -> LoadedModel:
        key = key or self.default_key
        if key not in self.models:
            raise UnknownModel(key)
        model = self.models[key]
        if not model.available:
            raise ModelUnavailable(f"Model '{key}' is not available: {model.error}")
        return model

    def available_keys(self) -> list[str]:
        return [k for k, m in self.models.items() if m.available]

    def version_warnings(self) -> list[str]:
        out = []
        for key, m in self.models.items():
            if m.available and m.trained_sklearn_version and m.trained_sklearn_version != sklearn.__version__:
                out.append(f"{key} was trained with scikit-learn {m.trained_sklearn_version} "
                           f"but {sklearn.__version__} is installed.")
        return out

    # --------------------------------------------------------------- prediction
    def predict(self, frame: pd.DataFrame, key: str | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Return (class ids, probabilities) for a validated frame; probabilities follow ``class_ids``."""
        model = self.get(key)
        pipeline = model.pipeline
        classes = [int(c) for c in pipeline.classes_]
        predicted = np.asarray(pipeline.predict(frame)).astype(int)
        proba = np.zeros((len(frame), len(self.class_ids)))
        if hasattr(pipeline, "predict_proba"):
            raw = pipeline.predict_proba(frame)
            for column, class_id in enumerate(classes):
                proba[:, self.class_ids.index(class_id)] = raw[:, column]
        else:  # no probability available: one-hot of the predicted class
            for row, class_id in enumerate(predicted):
                proba[row, self.class_ids.index(int(class_id))] = 1.0
        return predicted, proba

    # --------------------------------------------------------------- reporting
    def metrics_for(self, key: str) -> dict | None:
        spec = next(s for s in MODEL_SPECS if s.key == key)
        row = self._comparison.get(spec.metrics_name)
        if row is None:
            return None
        keep = ("accuracy", "balanced_accuracy", "precision_macro", "recall_macro", "f1_macro",
                "qwk", "roc_auc_ovr_macro", "cv_f1_macro_mean", "cv_f1_macro_std", "fit_time_s")
        return {k: row[k] for k in keep if k in row and row[k] is not None}

    def feature_importance(self, key: str) -> dict | None:
        """Importance per original feature for tree models (one-hot columns are summed back)."""
        model = self.get(key)
        if model._importance is not None:
            return model._importance or None
        pipeline = model.pipeline
        try:
            importances = pipeline.named_steps["clf"].feature_importances_
            names = pipeline.named_steps["prep"].get_feature_names_out()
        except (AttributeError, KeyError):
            model._importance = {}
            return None
        totals: dict[str, float] = {}
        for name, value in zip(names, importances):
            original = name.split("__", 1)[1]
            original = "zipcode" if original.startswith("zipcode_") else original
            totals[original] = totals.get(original, 0.0) + float(value)
        model._importance = dict(sorted(totals.items(), key=lambda kv: -kv[1]))
        return model._importance

    def describe(self, key: str) -> dict:
        model = self.models[key]
        return {
            "key": key,
            "label": model.spec.label,
            "available": model.available,
            "default": key == self.default_key,
            "error": model.error,
            "metrics": self.metrics_for(key),
            "trained_sklearn_version": model.trained_sklearn_version,
        }
