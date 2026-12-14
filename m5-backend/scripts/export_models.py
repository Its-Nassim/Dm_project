"""Export the five models that M4 benchmarked but did not deploy.

The SVM already ships as ``m4-decision-tree/model/house_model.joblib`` and is used as is. This script
refits Zero-R, K-NN, Decision Tree, Random Forest and Gaussian Naive Bayes with the best parameters M4
found (``m4-decision-tree/results/best_*.csv``) on the official M3 training split, then writes one
joblib file per model and a ``manifest.json`` in ``m5-backend/models``.

    python m5-backend/scripts/export_models.py            # five models, about one minute
    python m5-backend/scripts/export_models.py --svm      # also refit the SVM (about five minutes)

Training is offline: the web application only ever loads these files.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "m3-preprocessing" / "src"))
import matplotlib  # noqa: E402

matplotlib.use("Agg")  # m3_tools imports pyplot
from m3_tools import FEATURE_ORDER, make_model_pipeline  # noqa: E402

RANDOM_STATE = 42
SPLIT = ROOT / "m3-preprocessing" / "data" / "split"
RESULTS = ROOT / "m4-decision-tree" / "results"
OUT = ROOT / "m5-backend" / "models"

# key -> (name in M3's MODEL_ZOO, best-parameters file written by M4)
PLAN = {
    "zero_r": ("Zero-R", None),
    "knn": ("KNN", "best_knn.csv"),
    "decision_tree": ("Decision Tree", "best_decision_tree.csv"),
    "random_forest": ("Random Forest", "best_random_forest.csv"),
    "naive_bayes": ("GaussianNB", "best_gaussiannb.csv"),
    "svm": ("SVM", "best_svm.csv"),
}


def best_params(filename: str | None) -> dict:
    if filename is None:
        return {}
    table = pd.read_csv(RESULTS / filename)
    return json.loads(table.loc[0, "best_params"])


def load_training_split() -> tuple[pd.DataFrame, pd.Series]:
    X = pd.read_csv(SPLIT / "X_train.csv", index_col=0, dtype={"zipcode": str})[FEATURE_ORDER]
    y = pd.read_csv(SPLIT / "y_train.csv", index_col=0).squeeze("columns").astype(int)
    return X, y


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--svm", action="store_true", help="also refit the SVM (slow)")
    parser.add_argument("--only", nargs="+", choices=list(PLAN), help="export only these models")
    args = parser.parse_args()

    keys = args.only or [k for k in PLAN if k != "svm" or args.svm]
    X, y = load_training_split()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    for key in keys:
        zoo_name, params_file = PLAN[key]
        params = best_params(params_file)
        pipeline = make_model_pipeline(zoo_name)
        if "random_state" in pipeline.named_steps["clf"].get_params():
            params.setdefault("clf__random_state", RANDOM_STATE)
        pipeline.set_params(**params)
        started = time.time()
        pipeline.fit(X, y)
        path = OUT / f"{key}.joblib"
        joblib.dump(pipeline, path, compress=3)
        manifest[key] = {
            "model": zoo_name,
            "params": params,
            "train_rows": len(X),
            "sklearn_version": sklearn.__version__,
            "pandas_version": pd.__version__,
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "fit_seconds": round(time.time() - started, 1),
            "size_mb": round(path.stat().st_size / 1e6, 2),
        }
        print(f"{key:14s} fitted in {manifest[key]['fit_seconds']:6.1f}s -> {path.name} "
              f"({manifest[key]['size_mb']} MB)")

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"manifest written to {manifest_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
