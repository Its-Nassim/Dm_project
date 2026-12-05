"""Run the M4 experiments in reproducible stages.

Usage
-----
    python scripts/run_experiments.py --stage default
    python scripts/run_experiments.py --stage dt
    python scripts/run_experiments.py --stage tune
    python scripts/run_experiments.py --stage svm
    python scripts/run_experiments.py --stage final
    python scripts/run_experiments.py --stage extras
    python scripts/run_experiments.py --stage all

Every stage writes its tables to ``results/``, its figures to
``docs/figures/`` and (for the last stage) the deployable pipeline to
``model/house_model.joblib``.  The stages are idempotent: rerunning one
overwrites only its own artifacts.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import (GroupShuffleSplit, StratifiedKFold,
                                     cross_val_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier, plot_tree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
import m4_core as C  # noqa: E402
from m3_tools import (FEATURE_ORDER, LABELS, RANDOM_STATE, make_model_pipeline,
                      prepare_input)  # noqa: E402

RESULTS = C.RESULTS
FIGURES = C.FIGURES
MODEL_DIR = C.MODEL_DIR
TABLES = C.TABLES
CLASSES = C.CLASSES
CLASS_NAMES = C.CLASS_NAMES

DEFAULT_CSV = RESULTS / "default_benchmark.csv"
TUNED_CSV = RESULTS / "tuned_benchmark.csv"
FINAL_CSV = RESULTS / "final_comparison.csv"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def safe(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def save_eval(name, model, y_pred, y_score, cv_scores, fit_time):
    """Persist every number needed to audit one fitted model."""
    row = {"model": name, **C.metric_suite(C.y_test, y_pred, y_score),
           "cv_f1_macro_mean": float(np.mean(cv_scores)),
           "cv_f1_macro_std": float(np.std(cv_scores)),
           "fit_time_s": float(fit_time)}
    cm = confusion_matrix(C.y_test, y_pred, labels=CLASSES)
    report = C.classification_report(C.y_test, y_pred, labels=CLASSES,
                                     target_names=CLASS_NAMES,
                                     zero_division=0, output_dict=True)
    tag = safe(name)
    np.save(RESULTS / f"preds_{tag}.npy", y_pred)
    if y_score is not None:
        np.save(RESULTS / f"scores_{tag}.npy", y_score)
    pd.Series(cv_scores, name="cv_f1_macro").to_csv(
        RESULTS / f"cv_scores_{tag}.csv", index=False)
    pd.DataFrame(cm, index=CLASS_NAMES, columns=CLASS_NAMES).to_csv(
        RESULTS / f"cm_{tag}.csv")
    pd.DataFrame(report).T.to_csv(RESULTS / f"report_{tag}.csv")
    return row, cm


def markdown_table(df, path, floatfmt=".3f"):
    cols = list(df.columns)
    lines = ["| " + " | ".join([df.index.name or "model"] + cols) + " |",
             "|" + "|".join(["---"] * (len(cols) + 1)) + "|"]
    for idx, row in df.iterrows():
        cells = [str(idx)]
        for c in cols:
            v = row[c]
            cells.append(f"{v:{floatfmt}}" if isinstance(v, (float, np.floating))
                         else str(v))
        lines.append("| " + " | ".join(cells) + " |")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Stage 1 - default benchmark (no tuning)
# --------------------------------------------------------------------------- #
def stage_default():
    log("Stage 1/4 - default benchmark")
    rows = []
    for name in C.MODEL_NAMES:
        log(f"  default {name}")
        t0 = time.perf_counter()
        row, model, cm, report, y_pred, y_score, cvres = C.evaluate_fitted(
            make_model_pipeline(name), C.X_train, C.y_train, C.X_test,
            C.y_test, name=name)
        fit_time = time.perf_counter() - t0
        row["fit_time_s"] = fit_time
        rows.append(row)
        tag = safe(name)
        np.save(RESULTS / f"preds_default_{tag}.npy", y_pred)
        if y_score is not None:
            np.save(RESULTS / f"scores_default_{tag}.npy", y_score)
        pd.Series(cvres["test_f1_macro"]).to_csv(
            RESULTS / f"cv_scores_default_{tag}.csv", index=False)
        pd.DataFrame(cm, index=CLASS_NAMES, columns=CLASS_NAMES).to_csv(
            RESULTS / f"cm_default_{tag}.csv")
        pd.DataFrame(report).T.to_csv(RESULTS / f"report_default_{tag}.csv")
    table = C.results_frame(rows)
    table.to_csv(DEFAULT_CSV)
    C.plot_comparison(table, "m4_default_comparison.png")
    markdown_table(table[["accuracy", "balanced_accuracy", "f1_macro",
                          "roc_auc_ovr_macro", "cv_f1_macro_mean",
                          "cv_f1_macro_std"]].round(3),
                   TABLES / "m4_default_benchmark.md")
    log(f"  default benchmark saved ({table.shape[0]} models)")
    return table


# --------------------------------------------------------------------------- #
# Stage 2 - Decision Tree deep dive
# --------------------------------------------------------------------------- #
def stage_dt():
    log("Stage 2/4 - Decision Tree deep dive")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    pipe = make_model_pipeline("Decision Tree")

    # 1. Gini vs Entropy at several depths.
    log("  gini/entropy x depth")
    rows = []
    depths = [4, 6, 8, 10, 12, 16, None]
    for crit in ["gini", "entropy"]:
        for depth in depths:
            p = clone(pipe).set_params(clf__criterion=crit,
                                      clf__max_depth=depth)
            s = cross_val_score(p, C.X_train, C.y_train, cv=skf,
                                scoring="f1_macro", n_jobs=-1)
            rows.append({"criterion": crit, "max_depth": str(depth),
                         "cv_f1_mean": s.mean(), "cv_f1_std": s.std()})
    gd = pd.DataFrame(rows)
    gd.to_csv(RESULTS / "dt_gini_entropy.csv", index=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    for crit, marker in [("gini", "o"), ("entropy", "s")]:
        sub = gd[gd.criterion == crit]
        ax.errorbar(sub["max_depth"], sub["cv_f1_mean"],
                    yerr=sub["cv_f1_std"], marker=marker, capsize=3,
                    label=crit)
    ax.set_title("Decision Tree - Gini vs Entropy (validation croisee 5 plis)")
    ax.set_xlabel("max_depth")
    ax.set_ylabel("F1 macro CV")
    ax.set_ylim(0, 1)
    ax.legend()
    fig.tight_layout()
    C.savefig(fig, "m4_dt_gini_entropy.png")

    # 2. Validation curve: max_depth.
    log("  validation curve max_depth")
    _, tr, va = C.plot_validation_curve(
        pipe, C.X_train, C.y_train, "clf__max_depth",
        [2, 4, 6, 8, 10, 12, 16, 20, None], "Decision Tree",
        "m4_dt_validation_max_depth.png")
    pd.DataFrame({"max_depth": [str(x) for x in [2, 4, 6, 8, 10, 12, 16, 20, None]],
                  "train_mean": tr.mean(1), "train_std": tr.std(1),
                  "val_mean": va.mean(1), "val_std": va.std(1)}).to_csv(
        RESULTS / "dt_validation_max_depth.csv", index=False)

    # 3. Validation curve: min_samples_leaf.
    log("  validation curve min_samples_leaf")
    leaves = [1, 2, 5, 10, 20, 50, 100]
    _, tr, va = C.plot_validation_curve(
        pipe, C.X_train, C.y_train, "clf__min_samples_leaf", leaves,
        "Decision Tree", "m4_dt_validation_min_leaf.png")
    pd.DataFrame({"min_samples_leaf": leaves,
                  "train_mean": tr.mean(1), "train_std": tr.std(1),
                  "val_mean": va.mean(1), "val_std": va.std(1)}).to_csv(
        RESULTS / "dt_validation_min_leaf.csv", index=False)

    # 4. Cost-complexity pruning path, alpha selected by 5-fold CV.
    log("  cost-complexity pruning path")
    prep = C.get_preprocessor(None)
    Xtr = prep.fit_transform(C.X_train)
    base = DecisionTreeClassifier(random_state=RANDOM_STATE)
    path = base.cost_complexity_pruning_path(Xtr, C.y_train)
    alphas = np.unique(path.ccp_alphas)
    pos = alphas[alphas > 0]
    if len(pos) > 18:
        pos = pos[np.unique(np.linspace(0, len(pos) - 1, 18).astype(int))]
    alpha_grid = np.r_[0.0, pos]
    rows = []
    for alpha in alpha_grid:
        p = clone(pipe).set_params(clf__ccp_alpha=float(alpha))
        s = cross_val_score(p, C.X_train, C.y_train, cv=skf,
                            scoring="f1_macro", n_jobs=-1)
        leaves_n = DecisionTreeClassifier(
            ccp_alpha=float(alpha), random_state=RANDOM_STATE
        ).fit(Xtr, C.y_train).get_n_leaves()
        rows.append({"ccp_alpha": float(alpha), "n_leaves": int(leaves_n),
                     "cv_f1_mean": s.mean(), "cv_f1_std": s.std()})
    cc = pd.DataFrame(rows).sort_values("ccp_alpha")
    cc.to_csv(RESULTS / "dt_ccp_alpha.csv", index=False)
    fig, ax1 = plt.subplots(figsize=(10, 5))
    ax1.errorbar(cc["ccp_alpha"], cc["cv_f1_mean"], yerr=cc["cv_f1_std"],
                 marker="o", capsize=3, color="#4c72b0", label="F1 macro CV")
    ax1.set_xscale("symlog", linthresh=1e-5)
    ax1.set_xlabel("ccp_alpha (echelle log)")
    ax1.set_ylabel("F1 macro CV")
    ax1.set_title("Elagage par cout-complexite - selection de ccp_alpha")
    ax2 = ax1.twinx()
    ax2.plot(cc["ccp_alpha"], cc["n_leaves"], "s--", color="#c44e52",
             alpha=.6, label="feuilles")
    ax2.set_ylabel("Nombre de feuilles")
    fig.tight_layout()
    C.savefig(fig, "m4_dt_ccp_alpha.png")
    best_alpha = float(cc.loc[cc["cv_f1_mean"].idxmax(), "ccp_alpha"])
    log(f"  best ccp_alpha={best_alpha:.6g} "
        f"(CV F1={cc['cv_f1_mean'].max():.4f})")

    # 5. Learning curve.
    log("  DT learning curve")
    C.plot_learning_curve(pipe, C.X_train, C.y_train, "Decision Tree",
                          "m4_dt_learning_curve.png")

    # 6. Joint randomized search (criterion, depth, leaf, split, weight, alpha).
    log("  DT RandomizedSearchCV (40 candidates x 5 folds)")
    grid = {
        "clf__criterion": ["gini", "entropy"],
        "clf__max_depth": [6, 8, 10, 12, 16, 20, None],
        "clf__min_samples_split": [2, 5, 10, 20, 30],
        "clf__min_samples_leaf": [1, 2, 5, 10, 20],
        "clf__class_weight": [None, "balanced"],
        "clf__ccp_alpha": [0.0, best_alpha],
    }
    search, best = C.tune("Decision Tree", C.X_train, C.y_train, grid,
                          search="random", n_iter=40, tag="dt")
    joint = search.best_estimator_
    joint_cv = [search.cv_results_[f"split{i}_test_score"][search.best_index_]
                for i in range(5)]
    joint_pred = joint.predict(C.X_test)
    joint_row, joint_cm = save_eval(
        "Decision Tree (joint search)", joint, joint_pred,
        C._scores(joint, C.X_test), joint_cv, best["search_time_s"])
    pd.DataFrame([joint_row]).to_csv(RESULTS / "dt_joint_metrics.csv",
                                     index=False)

    # 7. Pruned-only tree (alpha from CV, defaults elsewhere).
    log("  pruned DT evaluation")
    pruned = clone(pipe).set_params(clf__ccp_alpha=best_alpha)
    p_cv = cross_val_score(pruned, C.X_train, C.y_train, cv=skf,
                           scoring="f1_macro", n_jobs=-1)
    t0 = time.perf_counter()
    pruned.fit(C.X_train, C.y_train)
    p_fit = time.perf_counter() - t0
    p_pred = pruned.predict(C.X_test)
    p_row, p_cm = save_eval("Decision Tree (tuned)", pruned, p_pred,
                            C._scores(pruned, C.X_test), p_cv, p_fit)
    pd.DataFrame([p_row]).to_csv(RESULTS / "dt_pruned_metrics.csv",
                                 index=False)
    C.plot_confusion(p_cm, "Decision Tree elague (ccp_alpha)",
                     "m4_dt_pruned_confusion.png")

    # Keep the best of the two by CV F1 macro.
    if p_row["cv_f1_macro_mean"] >= joint_row["cv_f1_macro_mean"]:
        winner, win_row, win_cm = "pruned", p_row, p_cm
        win_params = {"clf__ccp_alpha": best_alpha}
    else:
        winner, win_row, win_cm = "joint", joint_row, joint_cm
        win_params = json.loads(best["best_params"])
    pd.DataFrame([win_row]).to_csv(RESULTS / "dt_tuned_metrics.csv",
                                   index=False)
    pd.DataFrame([{"model": "Decision Tree", "best_cv_f1_macro":
                   win_row["cv_f1_macro_mean"],
                   "best_params": json.dumps(win_params),
                   "selection": winner,
                   "n_candidates": len(search.cv_results_["params"])}]).to_csv(
        RESULTS / "best_decision_tree.csv", index=False)
    C.plot_confusion(win_cm, "Decision Tree (tuned)",
                     "m4_dt_confusion.png")

    # 8. Tree visualisation + importances of the winning tree.
    final_dt = pruned if winner == "pruned" else joint
    clf = final_dt.named_steps["clf"]
    names = final_dt.named_steps["prep"].get_feature_names_out()
    fig, ax = plt.subplots(figsize=(22, 10))
    plot_tree(clf, max_depth=3,
              feature_names=[n.split("__")[-1] for n in names],
              class_names=CLASS_NAMES, filled=True, rounded=True,
              fontsize=8, ax=ax)
    ax.set_title(f"Decision Tree - 3 premiers niveaux "
                 f"(profondeur={clf.get_depth()}, feuilles={clf.get_n_leaves()})")
    fig.tight_layout()
    C.savefig(fig, "m4_dt_tree.png")
    imp = C.aggregate_importance(clf.feature_importances_, names)
    imp.to_csv(RESULTS / "dt_feature_importance.csv")
    C.plot_importances(imp, "Decision Tree - importances agregees (one-hot zipcode inclus)",
                       "m4_dt_importances.png")

    summary = {
        "selection": winner,
        "best_params": win_params,
        "cv_f1": win_row["cv_f1_macro_mean"],
        "test_f1": win_row["f1_macro"],
        "depth": int(clf.get_depth()),
        "leaves": int(clf.get_n_leaves()),
        "best_ccp_alpha": best_alpha,
        "joint_search_cv_f1": joint_row["cv_f1_macro_mean"],
        "pruned_cv_f1": p_row["cv_f1_macro_mean"],
    }
    (RESULTS / "dt_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float),
        encoding="utf-8")
    log(f"  DT winner: {winner} (CV F1={win_row['cv_f1_macro_mean']:.4f}, "
        f"depth={clf.get_depth()}, leaves={clf.get_n_leaves()})")
    return summary


# --------------------------------------------------------------------------- #
# Stage 3 - tuning every tunable model
# --------------------------------------------------------------------------- #
def stage_tune():
    log("Stage 3/4 - tuning KNN, Random Forest, GaussianNB, MultinomialNB, SVM")
    tuned_rows = []
    searches = {}

    configs = {
        "KNN": ("grid", {
            "clf__n_neighbors": [3, 5, 7, 11, 15, 21],
            "clf__weights": ["uniform", "distance"],
            "clf__metric": ["euclidean", "manhattan"],
        }, 0),
        "Random Forest": ("random", {
            "clf__n_estimators": [150, 250],
            "clf__max_depth": [10, 16, None],
            "clf__min_samples_leaf": [1, 3, 5],
            "clf__max_features": ["sqrt", "log2"],
            "clf__class_weight": [None, "balanced_subsample"],
            "clf__n_jobs": [1],
        }, 8),
        "GaussianNB": ("grid", {
            "clf__var_smoothing": [1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5],
        }, 0),
        "MultinomialNB": ("grid", {
            "clf__alpha": [0.01, 0.1, 0.5, 1.0, 2.0, 5.0],
        }, 0),
        "SVM": ("random", {
            "clf__kernel": ["rbf"],
            "clf__C": [10, 30, 100],
            "clf__gamma": [0.003, 0.01, 0.03],
            "clf__class_weight": [None, "balanced"],
            "clf__cache_size": [2000],
        }, 4),
    }

    for name, (kind, grid, n_iter) in configs.items():
        log(f"  tuning {name} ({kind})")
        search, best = C.tune(name, C.X_train, C.y_train, grid,
                              search=kind, n_iter=n_iter, tag="tuned")
        searches[name] = search
        model = search.best_estimator_
        cv_best = [search.cv_results_[f"split{i}_test_score"][search.best_index_]
                   for i in range(5)]
        y_pred = model.predict(C.X_test)
        row, cm = save_eval(f"{name} (tuned)", model, y_pred,
                            C._scores(model, C.X_test), cv_best,
                            best["search_time_s"])
        tuned_rows.append(row)
        pd.DataFrame([best]).to_csv(
            RESULTS / f"best_{name.replace(' ', '_').lower()}.csv", index=False)
        C.plot_confusion(cm, f"{name} (tuned)",
                         f"m4_cm_{name.replace(' ', '_').lower()}.png")
        log(f"    best CV F1={best['best_cv_f1_macro']:.4f}")

    # Decision Tree row comes from stage 2 (already tuned).
    dt_row = pd.read_csv(RESULTS / "dt_tuned_metrics.csv").iloc[0].to_dict()
    tuned_rows.append(dt_row)
    table = C.results_frame(tuned_rows)
    table.to_csv(TUNED_CSV)
    markdown_table(table[["accuracy", "balanced_accuracy", "f1_macro",
                          "roc_auc_ovr_macro", "cv_f1_macro_mean",
                          "cv_f1_macro_std"]].round(3),
                   TABLES / "m4_tuned_benchmark.md")
    log("  tuned benchmark saved")
    print(table[["accuracy", "f1_macro", "cv_f1_macro_mean"]].to_string())


# --------------------------------------------------------------------------- #
# Stage 3b - focused SVM grid (RBF)
# --------------------------------------------------------------------------- #
def stage_svm():
    """Refine the SVM on a small RBF grid after the broad randomized search.

    The randomized stage already showed that RBF dominates; a focused
    GridSearchCV around large C values then selects the final (C, gamma)
    without paying for slow linear-kernel fits.
    """
    log("Stage 3b/5 - focused SVM grid (RBF)")
    grid = {
        "clf__kernel": ["rbf"],
        "clf__C": [30, 100],
        "clf__gamma": [0.01, 0.03],
        "clf__class_weight": [None],
        "clf__cache_size": [2000],
    }
    search, best = C.tune("SVM", C.X_train, C.y_train, grid,
                          search="grid", tag="tuned")
    model = search.best_estimator_
    cv_best = [search.cv_results_[f"split{i}_test_score"][search.best_index_]
               for i in range(5)]
    y_pred = model.predict(C.X_test)
    row, cm = save_eval("SVM (tuned)", model, y_pred,
                        C._scores(model, C.X_test), cv_best,
                        best["search_time_s"])
    pd.DataFrame([best]).to_csv(RESULTS / "best_svm.csv", index=False)
    C.plot_confusion(cm, "SVM (tuned)", "m4_cm_svm.png")
    log(f"    best CV F1={best['best_cv_f1_macro']:.4f} "
        f"params={best['best_params']}")

    tuned = pd.read_csv(TUNED_CSV, index_col=0)
    tuned = tuned.drop(index="SVM (tuned)", errors="ignore")
    tuned = pd.concat([tuned, pd.DataFrame([row]).set_index("model")])
    order = ["KNN (tuned)", "Random Forest (tuned)", "GaussianNB (tuned)",
             "MultinomialNB (tuned)", "SVM (tuned)", "Decision Tree (tuned)"]
    tuned = tuned.loc[[name for name in order if name in tuned.index]]
    tuned.to_csv(TUNED_CSV)
    markdown_table(tuned[["accuracy", "balanced_accuracy", "f1_macro",
                          "roc_auc_ovr_macro", "cv_f1_macro_mean",
                          "cv_f1_macro_std"]].round(3),
                   TABLES / "m4_tuned_benchmark.md")
    log("  SVM row updated in the tuned benchmark")


# --------------------------------------------------------------------------- #
# Stage 4 - final selection, statistics, ablations, export
# --------------------------------------------------------------------------- #
def _pipeline_for_features(features):
    num = [c for c in features if c != "zipcode"]
    cat = ["zipcode"] if "zipcode" in features else []
    transformers = [("num", Pipeline([
        ("imp", SimpleImputer(strategy="median"))]), num)]
    if cat:
        transformers.append(("cat", Pipeline([
            ("imp", SimpleImputer(strategy="most_frequent")),
            ("oh", OneHotEncoder(handle_unknown="ignore",
                                 sparse_output=False))]), cat))
    return ColumnTransformer(transformers)


def _fit_eval_variant(name, features):
    """Fast, fixed DT used for the ablation study (same model for every row)."""
    Xtr, Xte = C.X_train[features], C.X_test[features]
    pipe = Pipeline([
        ("prep", _pipeline_for_features(features)),
        ("clf", DecisionTreeClassifier(max_depth=10, min_samples_leaf=5,
                                       class_weight="balanced",
                                       random_state=RANDOM_STATE)),
    ])
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    s = cross_val_score(pipe, Xtr, C.y_train, cv=skf, scoring="f1_macro",
                        n_jobs=-1)
    pipe.fit(Xtr, C.y_train)
    pred = pipe.predict(Xte)
    return {"variant": name, "n_features": len(features),
            "cv_f1_mean": s.mean(), "cv_f1_std": s.std(),
            "test_f1": f1_score(C.y_test, pred, average="macro")}


def _mcnemar(y_true, pred_a, pred_b):
    a, b = (pred_a == y_true), (pred_b == y_true)
    n01, n10 = int(np.sum(~a & b)), int(np.sum(a & ~b))
    if n01 + n10 == 0:
        return 1.0, n01, n10
    return float(stats.binomtest(n10, n10 + n01, 0.5).pvalue), n01, n10


def _bootstrap_f1_diff(y_true, pred_a, pred_b, n_boot=1000):
    rng = np.random.default_rng(RANDOM_STATE)
    n = len(y_true)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        ya = y_true[idx]
        diffs[i] = (f1_score(ya, pred_a[idx], average="macro", zero_division=0)
                    - f1_score(ya, pred_b[idx], average="macro", zero_division=0))
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def stage_final():
    log("Stage 4/4 - final model, statistics, ablations, export")
    default = pd.read_csv(DEFAULT_CSV, index_col=0)
    tuned = pd.read_csv(TUNED_CSV, index_col=0)

    # The six families required by the course, each with its best version.
    wanted = ["Zero-R", "KNN (tuned)", "Decision Tree (tuned)",
              "Random Forest (tuned)", "GaussianNB (tuned)", "SVM (tuned)"]
    rows = [default.loc["Zero-R"]] + [tuned.loc[w] for w in wanted[1:]]
    comparison = pd.DataFrame(rows, index=wanted)
    comparison.to_csv(FINAL_CSV)
    markdown_table(comparison[["accuracy", "balanced_accuracy", "f1_macro",
                               "roc_auc_ovr_macro", "cv_f1_macro_mean",
                               "cv_f1_macro_std"]].round(3),
                   TABLES / "m4_final_comparison.md")
    C.plot_comparison(comparison, "m4_all_models_comparison.png")

    best_name = comparison["cv_f1_macro_mean"].idxmax()
    clean_name = best_name.replace(" (tuned)", "")
    best_row = comparison.loc[best_name]
    log(f"  best model by CV F1 macro: {clean_name} "
        f"({best_row['cv_f1_macro_mean']:.4f})")

    # Refit the winner on the full training set with the selected parameters.
    params_file = RESULTS / f"best_{clean_name.replace(' ', '_').lower()}.csv"
    best_params = json.loads(pd.read_csv(params_file).iloc[0]["best_params"])
    pipe = make_model_pipeline(clean_name).set_params(**best_params)
    if clean_name == "SVM":
        pipe.set_params(clf__probability=True)
    t0 = time.perf_counter()
    pipe.fit(C.X_train, C.y_train)
    fit_time = time.perf_counter() - t0
    y_pred = pipe.predict(C.X_test)
    y_score = (pipe.predict_proba(C.X_test) if hasattr(pipe, "predict_proba")
               else C._scores(pipe, C.X_test))
    scores = C.metric_suite(C.y_test, y_pred, y_score)
    cm = confusion_matrix(C.y_test, y_pred, labels=CLASSES)
    cv_best = pd.read_csv(RESULTS / f"cv_scores_{safe(best_name)}.csv")[
        "cv_f1_macro"].to_numpy()
    final_row, cm = save_eval(f"{clean_name} (final)", pipe, y_pred, y_score,
                              cv_best, fit_time)
    # The deployed SVM is calibrated (probability=True); its probability-based
    # ROC-AUC/log-loss differ slightly from the decision-function scores used
    # during tuning.  Keep the final comparison table consistent with the
    # artifact that is actually shipped.
    for col in ("accuracy", "balanced_accuracy", "precision_macro",
                "recall_macro", "f1_macro", "f1_weighted", "qwk",
                "top2_accuracy", "roc_auc_ovr_macro", "log_loss"):
        if col in comparison.columns and col in final_row:
            comparison.loc[best_name, col] = final_row[col]
    comparison.to_csv(FINAL_CSV)
    markdown_table(comparison[["accuracy", "balanced_accuracy", "f1_macro",
                               "roc_auc_ovr_macro", "cv_f1_macro_mean",
                               "cv_f1_macro_std"]].round(3),
                   TABLES / "m4_final_comparison.md")
    C.plot_comparison(comparison, "m4_all_models_comparison.png")
    pd.DataFrame([final_row]).to_csv(RESULTS / "final_metrics.csv", index=False)
    C.plot_confusion(cm, f"{clean_name} (final)", "m4_final_confusion.png")
    pd.DataFrame(C.classification_report(C.y_test, y_pred, labels=CLASSES,
                                         target_names=CLASS_NAMES,
                                         zero_division=0, output_dict=True)).T.to_csv(
        RESULTS / "final_per_class.csv")

    # ROC / PR curves from the saved probability matrices (no refit needed).
    score_map = {}
    for name in wanted:
        f = RESULTS / f"scores_{safe(name)}.npy"
        if not f.exists():
            f = RESULTS / f"scores_default_{safe(name)}.npy"
        if f.exists():
            score_map[name.replace(" (tuned)", "")] = np.load(f)
    C.plot_roc_from_scores(score_map, C.y_test, "m4_roc_curves.png")
    C.plot_pr_from_scores(score_map, C.y_test, "m4_pr_curves_class3.png")

    # ---- Statistical comparison against the winner -----------------------
    log("  McNemar + bootstrap confidence intervals")
    final_pred = y_pred
    stat_rows = []
    for name in wanted:
        if name.replace(" (tuned)", "") == clean_name:
            continue
        pred_file = RESULTS / f"preds_{safe(name)}.npy"
        if not pred_file.exists():
            pred_file = RESULTS / f"preds_default_{safe(name)}.npy"
        if not pred_file.exists():
            continue
        other = np.load(pred_file)
        p, n01, n10 = _mcnemar(C.y_test.to_numpy(), final_pred, other)
        lo, hi = _bootstrap_f1_diff(C.y_test.to_numpy(), final_pred, other,
                                    n_boot=500)
        stat_rows.append({
            "compared_to": name,
            "mcnemar_p": p,
            "winner_only_correct": n01,
            "other_only_correct": n10,
            "f1_diff_bootstrap_lo95": lo,
            "f1_diff_bootstrap_hi95": hi,
        })
    stats_df = pd.DataFrame(stat_rows)
    stats_df.to_csv(RESULTS / "stat_tests.csv", index=False)
    stats_md = stats_df.copy()
    stats_md["mcnemar_p"] = stats_md["mcnemar_p"].map(lambda v: f"{v:.1e}")
    markdown_table(stats_md.set_index("compared_to").rename_axis("Comparé à"),
                   TABLES / "m4_stat_tests.md", floatfmt=".4f")

    # ---- Ablations --------------------------------------------------------
    log("  ablations")
    variants = [
        ("full", FEATURE_ORDER),
        ("no_price", [c for c in FEATURE_ORDER if c != "price"]),
        ("no_zipcode", [c for c in FEATURE_ORDER if c != "zipcode"]),
        ("no_sqft_living", [c for c in FEATURE_ORDER if c != "sqft_living"]),
        ("price_only", ["price"]),
    ]
    abl = pd.DataFrame([_fit_eval_variant(n, f) for n, f in variants])
    abl.to_csv(RESULTS / "ablation.csv", index=False)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(abl.variant, abl.test_f1, color="#4c72b0")
    ax.set_ylim(0, 1)
    ax.set_ylabel("F1 macro test")
    ax.set_title("Ablations - arbre de decision (profondeur=10, feuille=5)")
    fig.tight_layout()
    C.savefig(fig, "m4_ablation.png")

    # ---- Generalisation to unseen zipcodes --------------------------------
    log("  grouped split by zipcode")
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=RANDOM_STATE)
    tr_idx, te_idx = next(gss.split(C.X_train, C.y_train,
                                    groups=C.X_train["zipcode"]))
    Xgtr, Xgte = C.X_train.iloc[tr_idx], C.X_train.iloc[te_idx]
    ygtr, ygte = C.y_train.iloc[tr_idx], C.y_train.iloc[te_idx]
    gpipe = clone(pipe)
    gpipe.fit(Xgtr, ygtr)
    gpred = gpipe.predict(Xgte)
    grouped = pd.DataFrame([{
        "setting": "GroupShuffleSplit by zipcode (unseen locations)",
        "n_train": len(Xgtr), "n_test": len(Xgte),
        "test_f1": f1_score(ygte, gpred, average="macro"),
        "test_accuracy": float(np.mean(gpred == ygte)),
    }])
    grouped.to_csv(RESULTS / "grouped_zipcode.csv", index=False)
    log(f"    unseen-zipcode F1={grouped.iloc[0]['test_f1']:.4f}")

    # ---- Price perturbation sanity check ----------------------------------
    log("  price perturbation")
    base = C.X_test.iloc[0].to_dict()
    rows = []
    for mult in [0.5, 0.7, 0.85, 1.0, 1.15, 1.4, 1.7, 2.0]:
        h = dict(base)
        h["price"] = base["price"] * mult
        rowdf = prepare_input(pd.DataFrame([h]))
        pred = int(pipe.predict(rowdf)[0])
        proba = pipe.predict_proba(rowdf)[0] if hasattr(pipe, "predict_proba") else None
        rows.append({"price_multiplier": mult, "price": h["price"],
                     "predicted_class": pred, "label": LABELS[pred],
                     **({f"p_{i}": float(proba[i]) for i in range(4)}
                        if proba is not None else {})})
    pd.DataFrame(rows).to_csv(RESULTS / "price_perturbation.csv", index=False)

    # ---- Permutation importance of the deployed model ---------------------
    log("  permutation importance (1200-row test sample)")
    from sklearn.inspection import permutation_importance
    rng = np.random.default_rng(RANDOM_STATE)
    idx = rng.choice(len(C.X_test), size=min(1200, len(C.X_test)),
                     replace=False)
    Xs = C.X_test.iloc[idx].reset_index(drop=True)
    ys = C.y_test.iloc[idx].reset_index(drop=True)
    pi = permutation_importance(pipe, Xs, ys, n_repeats=5,
                                random_state=RANDOM_STATE, scoring="f1_macro",
                                n_jobs=1)
    pim = pd.DataFrame({"feature": FEATURE_ORDER,
                        "importance_mean": pi.importances_mean,
                        "importance_std": pi.importances_std}).sort_values(
        "importance_mean", ascending=False)
    pim.to_csv(RESULTS / "permutation_importance.csv", index=False)
    C.plot_importances(pim.set_index("feature")["importance_mean"],
                       f"Permutation importance - {clean_name}",
                       "m4_permutation_importance.png")

    # ---- Export -----------------------------------------------------------
    log("  export final pipeline")
    meta_extra = {
        "comparison_table": "results/final_comparison.csv",
        "roc_auc_ovr_macro": float(scores.get("roc_auc_ovr_macro", np.nan)),
        "qwk": float(scores.get("qwk", np.nan)),
        "top2_accuracy": float(scores.get("top2_accuracy", np.nan)),
        "trained_on_rows": int(len(C.X_train)),
        "test_rows": int(len(C.X_test)),
    }
    model_path, meta = C.export_model(pipe, clean_name, best_params, final_row,
                                      meta_extra)
    test_pred = pd.DataFrame({
        "y_true": C.y_test.to_numpy(),
        "y_pred": y_pred,
        "y_true_label": [LABELS[v] for v in C.y_test],
        "y_pred_label": [LABELS[v] for v in y_pred],
    })
    if y_score is not None:
        for i in CLASSES:
            test_pred[f"proba_{i}"] = y_score[:, i]
    test_pred.to_csv(RESULTS / "test_predictions.csv", index=False)
    log(f"  model: {model_path} ({model_path.stat().st_size / 1024 / 1024:.2f} MB)")

    # ---- Fresh-process load test -----------------------------------------
    log("  fresh-process load test")
    code = f"""
import json, sys
from pathlib import Path
import joblib, pandas as pd
sys.path.insert(0, r'{C.M3_DIR / 'src'}')
from m3_tools import prepare_input
model = joblib.load(Path(r'{model_path}'))
raw = {{'zipcode': '98115', 'price': 450000, 'bedrooms': 3, 'bathrooms': 2.0,
        'sqft_living': 1800, 'sqft_lot': 5000, 'floors': 1.0, 'waterfront': 0,
        'view': 0, 'condition': 3, 'grade': 7, 'sqft_above': 1800,
        'sqft_basement': 0, 'yr_built': 1960, 'renovated': 0}}
row = prepare_input(pd.DataFrame([raw]))
pred = int(model.predict(row)[0])
proba = model.predict_proba(row)[0].tolist() if hasattr(model, 'predict_proba') else None
print(json.dumps({{'pred': pred, 'proba': proba, 'sum': sum(proba) if proba else None}}))
"""
    out = subprocess.check_output([sys.executable, "-c", code], text=True,
                                  cwd=str(C.ROOT))
    (RESULTS / "load_test.txt").write_text(out, encoding="utf-8")
    log(f"  load test -> {out.strip()}")

    # ---- Metadata summary for the report ---------------------------------
    summary = {
        "best_model": clean_name,
        "best_params": best_params,
        "cv_f1_macro_mean": float(best_row["cv_f1_macro_mean"]),
        "cv_f1_macro_std": float(best_row["cv_f1_macro_std"]),
        "test_accuracy": float(final_row["accuracy"]),
        "test_f1_macro": float(final_row["f1_macro"]),
        "test_roc_auc_ovr_macro": float(final_row.get("roc_auc_ovr_macro", np.nan)),
        "test_qwk": float(final_row.get("qwk", np.nan)),
        "model_size_mb": round(model_path.stat().st_size / 1024 / 1024, 2),
        "fit_time_s": round(fit_time, 2),
    }
    (RESULTS / "final_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float),
        encoding="utf-8")
    log("  final stage done")


# --------------------------------------------------------------------------- #
# Stage 5 - complementary studies requested by the syllabus
# --------------------------------------------------------------------------- #
def stage_extras():
    """KNN: impact of K and distance; SVM: comparison of kernels.

    Both studies use a stratified subsample so that the exhaustive 5-fold
    protocol stays affordable.  The main benchmark still tunes on the full
    training set.
    """
    from sklearn.model_selection import train_test_split as tts

    log("Stage 5/5 - KNN (K, distance) and SVM (kernel) studies")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

    # ---- KNN: K and distance ---------------------------------------------
    _, Xk, _, yk = tts(C.X_train, C.y_train, train_size=5000,
                       stratify=C.y_train, random_state=RANDOM_STATE)
    knn_rows = []
    for metric in ["euclidean", "manhattan"]:
        for k in [3, 5, 7, 11, 15, 21, 31, 45]:
            pipe = make_model_pipeline("KNN").set_params(
                clf__n_neighbors=k, clf__weights="distance",
                clf__metric=metric)
            t0 = time.perf_counter()
            scores = cross_val_score(pipe, Xk, yk, cv=skf,
                                     scoring="f1_macro", n_jobs=-1)
            knn_rows.append({
                "metric": metric, "k": k,
                "cv_f1_mean": float(scores.mean()),
                "cv_f1_std": float(scores.std()),
                "fit_time_s": round(time.perf_counter() - t0, 2),
            })
            log(f"    KNN {metric:<9} k={k:<2} F1={scores.mean():.4f}")
    knn = pd.DataFrame(knn_rows)
    knn.to_csv(RESULTS / "knn_k_curve.csv", index=False)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    for metric, color in [("euclidean", "#4c72b0"), ("manhattan", "#dd8452")]:
        part = knn[knn.metric == metric]
        ax.errorbar(part.k, part.cv_f1_mean, yerr=part.cv_f1_std,
                    marker="o", capsize=3, label=metric, color=color)
    ax.set_xlabel("Nombre de voisins K")
    ax.set_ylabel("F1 macro (CV 5 plis)")
    ax.set_title("KNN - impact de K et de la distance (5 000 logements)")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    C.savefig(fig, "m4_knn_k_curve.png")

    # ---- SVM: kernels ------------------------------------------------------
    best_svm = json.loads(pd.read_csv(RESULTS / "best_svm.csv").iloc[0]
                          ["best_params"])
    C_best = float(best_svm.get("clf__C", 1.0))
    gamma_best = best_svm.get("clf__gamma", "scale")
    weight_best = best_svm.get("clf__class_weight", None)
    _, Xs, _, ys = tts(C.X_train, C.y_train, train_size=6000,
                       stratify=C.y_train, random_state=RANDOM_STATE)
    configs = [
        ("rbf", None, gamma_best),
        ("linear", None, "scale"),
        ("poly", 2, gamma_best),
        ("poly", 3, gamma_best),
    ]
    svm_rows = []
    for kernel, degree, gamma in configs:
        params = {"clf__kernel": kernel, "clf__C": C_best,
                  "clf__gamma": gamma, "clf__class_weight": weight_best}
        if degree is not None:
            params["clf__degree"] = degree
        pipe = make_model_pipeline("SVM").set_params(**params)
        t0 = time.perf_counter()
        scores = cross_val_score(pipe, Xs, ys, cv=skf,
                                 scoring="f1_macro", n_jobs=-1)
        label = kernel if degree is None else f"poly-{degree}"
        svm_rows.append({
            "kernel": kernel, "degree": degree or "",
            "C": C_best, "gamma": gamma,
            "cv_f1_mean": float(scores.mean()),
            "cv_f1_std": float(scores.std()),
            "fit_time_s": round(time.perf_counter() - t0, 2),
        })
        log(f"    SVM {label:<7} F1={scores.mean():.4f} "
            f"({time.perf_counter() - t0:.0f}s)")
    svm = pd.DataFrame(svm_rows)
    svm.to_csv(RESULTS / "svm_kernels.csv", index=False)
    labels = [("linear" if r.kernel == "linear" else
               ("rbf" if r.kernel == "rbf" else f"poly-{r.degree}"))
              for r in svm.itertuples()]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(labels, svm.cv_f1_mean, yerr=svm.cv_f1_std, capsize=4,
           color=["#4c72b0", "#55a868", "#c44e52", "#8172b2"])
    ax.set_ylim(0, 1)
    ax.set_ylabel("F1 macro (CV 5 plis)")
    ax.set_title("SVM - comparaison des noyaux (6 000 logements)")
    for i, v in enumerate(svm.cv_f1_mean):
        ax.text(i, v + 0.02, f"{v:.3f}", ha="center", fontsize=9)
    fig.tight_layout()
    C.savefig(fig, "m4_svm_kernels.png")

    markdown_table(knn.pivot_table(index="k", columns="metric",
                                   values="cv_f1_mean").round(3),
                   TABLES / "m4_knn_k_curve.md")
    svm_display = svm.assign(model=labels).set_index("model")[
        ["degree", "cv_f1_mean", "cv_f1_std", "fit_time_s"]]
    markdown_table(svm_display.round(3), TABLES / "m4_svm_kernels.md")
    log("  complementary studies saved")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["default", "dt", "tune", "svm", "final", "extras",
                             "all"])
    args = ap.parse_args()
    _, X_train, X_test, y_train, y_test = C.load_split()
    C.X_train, C.X_test, C.y_train, C.y_test = X_train, X_test, y_train, y_test
    log(f"data: train={X_train.shape}, test={X_test.shape}")
    if args.stage in ("default", "all"):
        stage_default()
    if args.stage in ("dt", "all"):
        stage_dt()
    if args.stage in ("tune", "all"):
        stage_tune()
    if args.stage in ("svm", "all"):
        stage_svm()
    if args.stage in ("final", "all"):
        stage_final()
    if args.stage in ("extras", "all"):
        stage_extras()


if __name__ == "__main__":
    main()
