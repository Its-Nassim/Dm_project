# Handoff: data, target and interfaces

This file lists the artefacts that exist in the repository and the rules for using them. Paths are relative to the repository root.

## What exists

| File | What it is | Who uses it |
|---|---|---|
| `Data_Cleaning/data/raw/usa_house_data.csv` | Raw Kaggle file, 21,613 rows x 21 columns, never edited. | M1 |
| `Data_Cleaning/data/processed/house_clean.csv` | 21,428 rows x 17 columns. Raw data minus duplicate/invalid records; no target. | M1 (EDA), M2 (input), M3/M4 (via M2 labels) |
| `Data_Cleaning/sample_data/sample_houses.csv` | 30-row reproducible sample (`RANDOM_STATE = 42`). | demos, smoke tests |
| `Data_Cleaning/src/cleaning.py` | `clean(df)` and the individual cleaning steps. | notebook 02, tests |
| `Data_Cleaning/src/validation.py` | `validate_cleaned_data(df)`, `validate_house_input(values, required_fields=...)`. | M1, M5 (form checks) |
| `Data_Cleaning/src/preprocessing.py` | `prepare_features`, `build_preprocessor`, `build_pipeline` (imputation/encoding/scaling inside a scikit-learn pipeline). | M3, M4 |
| `Target_creation/data/labeled/house_labeled.csv` | `house_clean.csv` + `price_category` (0-3), 21,428 rows. | M3, M4, complements |
| `Target_creation/data/labeled/target_helpers.csv` | `price_per_sqft`, `size_bucket`, `peer_median`, `peer_level`, `ratio`. **Never a model input.** | analysis only |
| `Target_creation/data/labeled/target_definition.md` | Source of truth for the target. | everyone |
| `Target_creation/data/labeled/feature_options.json` | Values/ranges for the form and the server. | M5, M6 |
| `Target_creation/data/labeled/example_houses.csv`, `example_houses_explained.csv` | One real example per class, with explanation. | M5, M6 |
| `m3-preprocessing/` | Preprocessing experiments, split files and `src/m3_tools.py`. | M3 |
| `m4-decision-tree/` | Models, tuning, metrics, `model/house_model.joblib`, tests. | M4, M5 |
| `m5-backend/` | Flask API (`app.py`, `house_api/`), API docs, tests. | M5, M6 |
| `Frontend/` | React/Vite site. | M6 |
| `complements/` | Streamlit app and the `housing` package (predictor, maps, quiz, negotiation...). | extras |
| `experiments/` | Complementary experiments and their CSV results. | report |
| `tests/` | Repository-level pytest suite (including `tests/test_data_cleaning.py`). | everyone, CI |
| `.github/workflows/tests.yml` | CI: root pytest, M4 tests, M5 tests, Frontend tests/build. | everyone |

## Loading the files correctly

```python
import pandas as pd

clean = pd.read_csv("Data_Cleaning/data/processed/house_clean.csv", dtype={"zipcode": str})
labelled = pd.read_csv("Target_creation/data/labeled/house_labeled.csv", dtype={"zipcode": str})

TARGET = "price_category"          # 0..3, ordered
X = labelled.drop(columns=[TARGET])  # then drop price/price_per_sqft via prepare_features
y = labelled[TARGET]
```

`zipcode` is a 5-digit category: always read it as text and one-hot encode it, never scale it. `house_clean.csv` has no target; `house_labeled.csv` has the target. Do not load `target_helpers.csv` into a model.

## Rules

**M1 (cleaning, EDA, tests)**
1. Use `Data_Cleaning/src/cleaning.py` and notebook `02_data_cleaning.ipynb`; do not edit the raw CSV or `house_clean.csv` by hand.
2. Keep `Data_Cleaning/reports/` aligned with the real files: counts, column lists and the target definition are those described in `data_dictionary.md` and `target_definition.md`.
3. Cleaning invariants are tested in `tests/test_data_cleaning.py` (row count, duplicate handling, impossible values).

**M2 (target)**
1. The target is defined only in `Target_creation/`; `Data_Cleaning/reports/target_definition.md` restates it and must match.
2. Keep the helper columns out of `house_labeled.csv`; put them in `target_helpers.csv`.
3. Any change to groups, bands, minimum group size or thresholds must be announced to every module before models are re-run.

**M3 and M4 (preprocessing, models, tuning)**
1. Imputation, encoding and scaling go inside a scikit-learn `Pipeline` and are fitted per training fold (`Data_Cleaning/src/preprocessing.py`).
2. Drop `price` and `price_per_sqft` from the features; never load `target_helpers.csv`.
3. Report the Zero-R baseline (58.6% accuracy) and the adjacent-class error rate next to every model.
4. Use `target_params`/labels from the M2 files; do not hard-code a second copy of the class labels.

**M5 (backend)**
- Reuse `validate_house_input` from `Data_Cleaning/src/validation.py` for form-style checks.
- Reuse the label list from `Target_creation/data/labeled/feature_options.json`; do not hard-code a second copy.
- Use `Target_creation/data/labeled/example_houses.csv` as a first end-to-end test of `/predict`.

**M6 (front end)**
- Display exactly the M2 labels (`Cheaper than average`, `Reasonable price`, `Over priced`, `Too over priced`); if the wording must change, change it with M2, not in the front end alone.
- `example_houses_explained.csv` maps a real row to the explanation shown to the user.

## Re-running the data stage

1. Keep `Data_Cleaning/data/raw/usa_house_data.csv` unchanged.
2. From `Data_Cleaning/notebooks/`, run `02_data_cleaning.ipynb` (it imports `src/cleaning.py` and `src/validation.py`).
3. Re-run `Target_creation/notebooks/M2_target_creation.ipynb` if the cleaned data or the target settings changed.
4. Run `python -m pytest` from the repository root before pushing.

## If something has to change after the freeze

Tell M2 first. Change the notebook and its documentation, regenerate `house_clean.csv` / `house_labeled.csv`, commit the regenerated files, and tell M1, M3, M4, M5 and M6 to re-run their notebooks. Never edit the exported CSVs by hand.
