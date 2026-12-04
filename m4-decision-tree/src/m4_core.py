"""M4 core utilities: reproducible benchmark, metrics, plots and export.

This module is the single source of truth for the M4 experiments.  The
notebook and the ``scripts/run_experiments.py`` runner both call it, so the
figures in the report can always be traced back to code that produced them.

Design rules
------------
* The official M3 split is used (never re-split here).
* Target helper columns are forbidden in X.
* Every model is a complete scikit-learn Pipeline (preprocessing + model).
* Test data is touched only for the final evaluation of a fitted model.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import clone
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             classification_report, cohen_kappa_score,
                             confusion_matrix, f1_score, log_loss,
                             precision_recall_curve, precision_score,
                             recall_score, roc_auc_score, roc_curve,
                             average_precision_score, top_k_accuracy_score,
                             brier_score_loss)
from sklearn.model_selection import (GridSearchCV, RandomizedSearchCV,
                                     StratifiedKFold, cross_validate,
                                     learning_curve, validation_curve)

ROOT = Path(__file__).resolve().parents[2]
M3_DIR = ROOT / "m3-preprocessing"
M4_DIR = ROOT / "m4-decision-tree"
RESULTS = M4_DIR / "results"
FIGURES = M4_DIR / "docs" / "figures"
TABLES = M4_DIR / "docs" / "tables"
MODEL_DIR = M4_DIR / "model"
for _d in (RESULTS, FIGURES, TABLES, MODEL_DIR):
    _d.mkdir(parents=True, exist_ok=True)

import sys
sys.path.insert(0, str(M3_DIR / "src"))
from m3_tools import (CATEGORICAL, FEATURE_ORDER, HELPER_COLUMNS, LABELS,
                      NUMERICAL, RANDOM_STATE, TARGET, get_preprocessor,
                      load_labeled, make_model_pipeline, prepare_input,
                      split_xy)  # noqa: E402

CLASSES = [0, 1, 2, 3]
CLASS_NAMES = [LABELS[c] for c in CLASSES]
MODEL_NAMES = ["Zero-R", "KNN", "Decision Tree", "Random Forest",
               "GaussianNB", "MultinomialNB", "SVM"]
PRIMARY_MODELS = ["Zero-R", "KNN", "Decision Tree", "Random Forest",
                  "GaussianNB", "SVM"]

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 120


# --------------------------------------------------------------------------- #
# Data contract
# --------------------------------------------------------------------------- #
def load_split():
    """Load the official M3 split and enforce the data contract."""
    labeled = load_labeled(M3_DIR / "data" / "labeled" / "house_labeled.csv")
    split_dir = M3_DIR / "data" / "split"
    X_train = pd.read_csv(split_dir / "X_train.csv", index_col=0,
                          dtype={"zipcode": str})
    X_test = pd.read_csv(split_dir / "X_test.csv", index_col=0,
                         dtype={"zipcode": str})
    y_train = pd.read_csv(split_dir / "y_train.csv", index_col=0).squeeze("columns")
    y_test = pd.read_csv(split_dir / "y_test.csv", index_col=0).squeeze("columns")
    X_train = X_train[FEATURE_ORDER]
    X_test = X_test[FEATURE_ORDER]
    assert_contract(X_train)
    assert_contract(X_test)
    assert list(y_train.unique()) == CLASSES or set(y_train.unique()) == set(CLASSES)
    return labeled, X_train, X_test, y_train.astype(int), y_test.astype(int)


def assert_contract(X: pd.DataFrame) -> None:
    """Fail loudly if a target helper leaks into the model input."""
    assert list(X.columns) == FEATURE_ORDER, (
        f"Feature order mismatch: {list(X.columns)}")
    leaked = [c for c in HELPER_COLUMNS if c in X.columns]
    assert not leaked, f"Target helper columns leaked into X: {leaked}"
    assert "price" in X.columns, "price must remain an input feature"
    assert X["price"].notna().all() and (X["price"] > 0).all(), "price must be > 0"
    assert X["zipcode"].dtype == object or str(X["zipcode"].dtype).startswith("str")


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def _scores(model, X):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)
    if hasattr(model, "decision_function"):
        return model.decision_function(X)
    return None


def metric_suite(y_true, y_pred, y_score=None) -> dict:
    out = {
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_weighted": f1_score(y_true, y_pred, average="weighted", zero_division=0),
        "qwk": cohen_kappa_score(y_true, y_pred, weights="quadratic"),
    }
    if y_score is not None:
        # Normalise decision scores to rows that sum to one for log-loss/top-k.
        if y_score.ndim == 2 and y_score.shape[1] == len(CLASSES):
            if y_score.min() < 0 or not np.allclose(y_score.sum(1), 1, atol=1e-2):
                y_score = np.exp(y_score - y_score.max(1, keepdims=True))
                y_score = y_score / y_score.sum(1, keepdims=True)
            out["top2_accuracy"] = top_k_accuracy_score(
                y_true, y_score, k=2, labels=CLASSES)
            out["roc_auc_ovr_macro"] = roc_auc_score(
                y_true, y_score, multi_class="ovr", average="macro", labels=CLASSES)
            out["log_loss"] = log_loss(y_true, np.clip(y_score, 1e-12, 1),
                                       labels=CLASSES)
        else:
            out["roc_auc_ovr_macro"] = roc_auc_score(
                y_true, y_score, multi_class="ovr", average="macro", labels=CLASSES)
    return out


def evaluate_fitted(model, X_train, y_train, X_test, y_test, name, cv=5):
    """Fit once, evaluate on test and cross-validate on train."""
    skf = StratifiedKFold(n_splits=cv, shuffle=True, random_state=RANDOM_STATE)
    scoring = {"accuracy": "accuracy", "f1_macro": "f1_macro",
               "balanced_accuracy": "balanced_accuracy"}
    t0 = time.perf_counter()
    cvres = cross_validate(clone(model), X_train, y_train, cv=skf,
                           scoring=scoring, n_jobs=-1, return_train_score=True)
    model.fit(X_train, y_train)
    fit_time = time.perf_counter() - t0
    y_pred = model.predict(X_test)
    y_score = _scores(model, X_test)
    scores = metric_suite(y_test, y_pred, y_score)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES)
    report = classification_report(y_test, y_pred, labels=CLASSES,
                                   target_names=CLASS_NAMES, zero_division=0,
                                   output_dict=True)
    row = {"model": name, **scores,
           "cv_accuracy_mean": cvres["test_accuracy"].mean(),
           "cv_accuracy_std": cvres["test_accuracy"].std(),
           "cv_f1_macro_mean": cvres["test_f1_macro"].mean(),
           "cv_f1_macro_std": cvres["test_f1_macro"].std(),
           "cv_balanced_accuracy_mean": cvres["test_balanced_accuracy"].mean(),
           "cv_balanced_accuracy_std": cvres["test_balanced_accuracy"].std(),
           "train_f1_macro_mean": cvres["train_f1_macro"].mean(),
           "fit_time_s": fit_time}
    return row, model, cm, report, y_pred, y_score, cvres


def results_frame(rows):
    df = pd.DataFrame(rows).set_index("model")
    cols = ["accuracy", "balanced_accuracy", "precision_macro", "recall_macro",
            "f1_macro", "f1_weighted", "qwk", "top2_accuracy",
            "roc_auc_ovr_macro", "log_loss", "cv_accuracy_mean",
            "cv_accuracy_std", "cv_f1_macro_mean", "cv_f1_macro_std",
            "cv_balanced_accuracy_mean", "cv_balanced_accuracy_std",
            "train_f1_macro_mean", "fit_time_s"]
    return df[[c for c in cols if c in df.columns]].round(4)


# --------------------------------------------------------------------------- #
# Plots
# --------------------------------------------------------------------------- #
def savefig(fig, name):
    path = FIGURES / name
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_confusion(cm, name, fname):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False, ax=axes[0],
                xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES)
    axes[0].set_title(f"Matrice de confusion - {name}")
    axes[0].set_xlabel("Predit")
    axes[0].set_ylabel("Reel")
    axes[0].tick_params(axis="x", rotation=25)
    cmn = cm.astype(float) / cm.sum(axis=1, keepdims=True)
    sns.heatmap(cmn, annot=True, fmt=".2f", cmap="Blues", cbar=False, ax=axes[1],
                xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES)
    axes[1].set_title(f"Matrice normalisee - {name}")
    axes[1].set_xlabel("Predit")
    axes[1].set_ylabel("Reel")
    axes[1].tick_params(axis="x", rotation=25)
    fig.tight_layout()
    return savefig(fig, fname)


def plot_roc_curves(models, X_test, y_test, fname="m4_roc_curves.png"):
    """One panel per model, one-vs-rest ROC curves for the 4 classes."""
    n = len(models)
    cols = 3
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 4.2 * rows))
    axes = np.atleast_1d(axes).ravel()
    y_bin = pd.get_dummies(y_test).reindex(columns=CLASSES, fill_value=0).values
    for ax, (name, model) in zip(axes, models.items()):
        scores = _scores(model, X_test)
        if scores is None:
            ax.axis("off")
            continue
        if scores.shape[1] == len(CLASSES):
            for i, c in enumerate(CLASSES):
                fpr, tpr, _ = roc_curve(y_bin[:, i], scores[:, i])
                auc = roc_auc_score(y_bin[:, i], scores[:, i])
                ax.plot(fpr, tpr, label=f"{LABELS[c]} ({auc:.3f})")
        ax.plot([0, 1], [0, 1], "k--", lw=1)
        ax.set_title(name, fontsize=10)
        ax.set_xlabel("Faux positifs")
        ax.set_ylabel("Vrais positifs")
        ax.legend(fontsize=6, loc="lower right")
    for ax in axes[n:]:
        ax.axis("off")
    fig.tight_layout()
    return savefig(fig, fname)


def plot_pr_curves(models, X_test, y_test, fname="m4_pr_curves_class3.png"):
    """Precision-recall curves on the minority class (Too over priced)."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    y_bin = (y_test == 3).astype(int).values
    for name, model in models.items():
        scores = _scores(model, X_test)
        if scores is None:
            continue
        s = scores[:, 3]
        prec, rec, _ = precision_recall_curve(y_bin, s)
        ap = average_precision_score(y_bin, s)
        axes[0].plot(rec, prec, label=f"{name} (AP={ap:.3f})")
    axes[0].set_title("Precision-Rappel - classe 3 (Too over priced)")
    axes[0].set_xlabel("Rappel")
    axes[0].set_ylabel("Precision")
    axes[0].legend(fontsize=8)
    # calibration-style reliability for class 3
    for name, model in models.items():
        scores = _scores(model, X_test)
        if scores is None:
            continue
        s = np.clip(scores[:, 3], 1e-6, 1 - 1e-6)
        bins = np.quantile(s, np.linspace(0, 1, 11))
        bins = np.unique(bins)
        idx = np.digitize(s, bins[1:-1])
        xs, ys = [], []
        for b in range(len(bins) - 1):
            m = idx == b
            if m.sum() >= 20:
                xs.append(s[m].mean())
                ys.append(y_bin[m].mean())
        axes[1].plot(xs, ys, "o-", label=name, ms=4)
    axes[1].plot([0, 1], [0, 1], "k--", lw=1)
    axes[1].set_title("Calibration - classe 3")
    axes[1].set_xlabel("Probabilite predite")
    axes[1].set_ylabel("Frequence reelle")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    return savefig(fig, fname)


def plot_roc_from_scores(score_map, y_test, fname="m4_roc_curves.png"):
    """ROC curves from saved probability matrices (one panel per model)."""
    n = len(score_map)
    cols = 3
    rows = max(1, (n + cols - 1) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 4.2 * rows))
    axes = np.atleast_1d(axes).ravel()
    y_bin = pd.get_dummies(pd.Series(y_test)).reindex(columns=CLASSES,
                                                      fill_value=0).values
    for ax, (name, scores) in zip(axes, score_map.items()):
        for i, c in enumerate(CLASSES):
            fpr, tpr, _ = roc_curve(y_bin[:, i], scores[:, i])
            auc = roc_auc_score(y_bin[:, i], scores[:, i])
            ax.plot(fpr, tpr, label=f"{LABELS[c]} ({auc:.3f})")
        ax.plot([0, 1], [0, 1], "k--", lw=1)
        ax.set_title(name, fontsize=10)
        ax.set_xlabel("Faux positifs")
        ax.set_ylabel("Vrais positifs")
        ax.legend(fontsize=6, loc="lower right")
    for ax in axes[n:]:
        ax.axis("off")
    fig.tight_layout()
    return savefig(fig, fname)


def plot_pr_from_scores(score_map, y_test, fname="m4_pr_curves_class3.png"):
    """Precision-recall and calibration-style curve for the minority class."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    y_bin = (np.asarray(y_test) == 3).astype(int)
    for name, scores in score_map.items():
        s = scores[:, 3]
        prec, rec, _ = precision_recall_curve(y_bin, s)
        ap = average_precision_score(y_bin, s)
        axes[0].plot(rec, prec, label=f"{name} (AP={ap:.3f})")
        sc = np.clip(s, 1e-6, 1 - 1e-6)
        bins = np.unique(np.quantile(sc, np.linspace(0, 1, 11)))
        idx = np.digitize(sc, bins[1:-1])
        xs, ys = [], []
        for b in range(len(bins) - 1):
            mask = idx == b
            if mask.sum() >= 20:
                xs.append(sc[mask].mean())
                ys.append(y_bin[mask].mean())
        axes[1].plot(xs, ys, "o-", label=name, ms=4)
    axes[0].set_title("Precision-Rappel - classe 3 (Too over priced)")
    axes[0].set_xlabel("Rappel")
    axes[0].set_ylabel("Precision")
    axes[0].legend(fontsize=8)
    axes[1].plot([0, 1], [0, 1], "k--", lw=1)
    axes[1].set_title("Calibration - classe 3")
    axes[1].set_xlabel("Probabilite predite")
    axes[1].set_ylabel("Frequence reelle")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    return savefig(fig, fname)


def plot_comparison(table, fname="m4_model_comparison.png"):
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    sub = table.sort_values("cv_f1_macro_mean")
    sub.plot(y=["accuracy", "f1_macro", "roc_auc_ovr_macro"], kind="barh",
             ax=axes[0], color=["#4c72b0", "#55a868", "#c44e52"])
    axes[0].set_title("Metriques test par modele")
    axes[0].set_xlim(0, 1)
    axes[0].legend(loc="lower right", fontsize=8)
    x = np.arange(len(table))
    axes[1].bar(x, table["cv_f1_macro_mean"], yerr=table["cv_f1_macro_std"],
                capsize=4, color="#4c72b0")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(table.index, rotation=35, ha="right")
    axes[1].set_ylabel("F1 macro CV")
    axes[1].set_title("Validation croisee 5-fold (moyenne +/- ecart-type)")
    axes[1].set_ylim(0, 1)
    fig.tight_layout()
    return savefig(fig, fname)


def plot_learning_curve(model, X, y, name, fname, cv=5):
    sizes, tr, va = learning_curve(
        model, X, y, cv=StratifiedKFold(n_splits=cv, shuffle=True,
                                        random_state=RANDOM_STATE),
        train_sizes=np.linspace(0.1, 1.0, 7), scoring="f1_macro",
        n_jobs=-1, shuffle=True, random_state=RANDOM_STATE)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(sizes, tr.mean(1), "o-", label="Train")
    ax.fill_between(sizes, tr.mean(1) - tr.std(1), tr.mean(1) + tr.std(1),
                    alpha=.15)
    ax.plot(sizes, va.mean(1), "s-", label="Validation")
    ax.fill_between(sizes, va.mean(1) - va.std(1), va.mean(1) + va.std(1),
                    alpha=.15)
    ax.set_xlabel("Taille du train")
    ax.set_ylabel("F1 macro")
    ax.set_title(f"Learning curve - {name}")
    ax.set_ylim(0, 1.02)
    ax.legend()
    return savefig(fig, fname), sizes, tr, va


def plot_validation_curve(model, X, y, param_name, param_range, name, fname,
                          cv=5):
    tr, va = validation_curve(
        model, X, y, param_name=param_name, param_range=param_range,
        cv=StratifiedKFold(n_splits=cv, shuffle=True, random_state=RANDOM_STATE),
        scoring="f1_macro", n_jobs=-1)
    labels = [str(p) for p in param_range]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(labels, tr.mean(1), "o-", label="Train")
    ax.fill_between(labels, tr.mean(1) - tr.std(1), tr.mean(1) + tr.std(1),
                    alpha=.15)
    ax.plot(labels, va.mean(1), "s-", label="Validation")
    ax.fill_between(labels, va.mean(1) - va.std(1), va.mean(1) + va.std(1),
                    alpha=.15)
    ax.set_xlabel(param_name.replace("clf__", ""))
    ax.set_ylabel("F1 macro")
    ax.set_title(f"Validation curve - {name}")
    ax.set_ylim(0, 1.02)
    ax.legend()
    fig.tight_layout()
    return savefig(fig, fname), tr, va


def aggregate_importance(importances, feature_names):
    """Aggregate one-hot zipcode columns and strip pipeline prefixes."""
    out = {}
    for imp, name in zip(importances, feature_names):
        base = re.sub(r"^(num|cat)__", "", name)
        if base.startswith("zipcode_"):
            base = "zipcode"
        out[base] = out.get(base, 0.0) + float(imp)
    return pd.Series(out).sort_values(ascending=False)


def plot_importances(series, title, fname, top=15):
    fig, ax = plt.subplots(figsize=(9, 6))
    series.head(top).sort_values().plot(kind="barh", ax=ax, color="#4c72b0")
    ax.set_title(title)
    ax.set_xlabel("Importance")
    fig.tight_layout()
    return savefig(fig, fname)


# --------------------------------------------------------------------------- #
# Tuning
# --------------------------------------------------------------------------- #
def tune(name, X_train, y_train, param_grid, search="grid", n_iter=20,
         cv=5, tag=None):
    pipe = make_model_pipeline(name)
    skf = StratifiedKFold(n_splits=cv, shuffle=True, random_state=RANDOM_STATE)
    if search == "grid":
        search_obj = GridSearchCV(
            pipe, param_grid, cv=skf, scoring="f1_macro", n_jobs=-1,
            return_train_score=True, refit=True, verbose=1)
    else:
        search_obj = RandomizedSearchCV(
            pipe, param_grid, n_iter=n_iter, cv=skf, scoring="f1_macro",
            n_jobs=-1, return_train_score=True, random_state=RANDOM_STATE,
            refit=True, verbose=1)
    t0 = time.perf_counter()
    search_obj.fit(X_train, y_train)
    elapsed = time.perf_counter() - t0
    best = {"model": name, "best_cv_f1_macro": search_obj.best_score_,
            "best_params": json.dumps(search_obj.best_params_),
            "search_time_s": elapsed,
            "n_candidates": len(search_obj.cv_results_["params"])}
    suffix = f"_{tag}" if tag else ""
    pd.DataFrame(search_obj.cv_results_).to_csv(
        RESULTS / f"cv_results_{name.replace(' ', '_').lower()}{suffix}.csv",
        index=False)
    return search_obj, best


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #
def _json_safe(obj):
    """Recursively convert numpy scalars and NaN/inf to JSON-safe values."""
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        return None if not np.isfinite(obj) else float(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def export_model(model, name, best_params, metrics, extra=None):
    model_path = MODEL_DIR / "house_model.joblib"
    joblib.dump(model, model_path)
    meta = {
        "model_name": name,
        "artifact": str(model_path.relative_to(ROOT)).replace("\\", "/"),
        "sklearn_version": __import__("sklearn").__version__,
        "pandas_version": pd.__version__,
        "numpy_version": np.__version__,
        "random_state": RANDOM_STATE,
        "target": TARGET,
        "classes": CLASSES,
        "labels": {str(k): v for k, v in LABELS.items()},
        "feature_order": FEATURE_ORDER,
        "categorical": CATEGORICAL,
        "numerical": NUMERICAL,
        "excluded_helper_columns": HELPER_COLUMNS,
        "best_params": best_params,
        "metrics": metrics,
        "trained_at_utc": pd.Timestamp.utcnow().isoformat(),
        "n_features": len(FEATURE_ORDER),
        "predict_proba": hasattr(model, "predict_proba"),
        "units": {"price": "USD", "sqft_living": "square feet",
                  "sqft_lot": "square feet", "sqft_above": "square feet",
                  "sqft_basement": "square feet"},
        "rules": {"price": "required and > 0"},
    }
    if extra:
        meta.update(extra)
    (MODEL_DIR / "model_metadata.json").write_text(
        json.dumps(_json_safe(meta), indent=2, ensure_ascii=False, default=float),
        encoding="utf-8")
    return model_path, meta
