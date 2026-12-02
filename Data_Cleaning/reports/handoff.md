
Do not start your final work until the freeze is announced (see `docs/target_definition.md` section 5).
Everything below is produced by one command: `python src/data_prep.py`.

## What exists in `data/processed/`

| File | What it is | Who uses it |
|---|---|---|
| `cleaned.csv` | Raw data minus data errors. No split, no target. | S1 (raw-data EDA, missingness) |
| `train.csv` | Training rows: features + `price_class_id` + `price_class`. Statistical outliers already removed. | S1, S3, S4 |
| `test.csv` | Held-out rows, same columns, **not outlier-filtered**. Use once, at the very end. | S3 (final evaluation) |
| `train_diagnostics.csv`, `test_diagnostics.csv` | `id`, `peer_median`, `price_ratio`, `peer_level`. These **define** the target. | Analysis and explanation only. **Never a model input.** |
| `target_params.json` | The frozen target definition: size-band edges, peer medians, class cut points, labels. | S5/S6 (show the comparable median), anyone who must reproduce a label |
| `example_houses.json` | One real test house per class, with its true class. | S6 (UI demo input), S5 (smoke test of `/predict`) |
| `pipeline_report.json` | Every count of the run (single source for the docs). | S6 (report), S2 |

## Loading the files correctly

```python
import pandas as pd
train = pd.read_csv("data/processed/train.csv", dtype={"zipcode": str})   # zipcode is a category
test  = pd.read_csv("data/processed/test.csv",  dtype={"zipcode": str})

TARGET = "price_class_id"                                   # 0..3, ordered
groups = train["id"]                                        # for grouped CV
X = train.drop(columns=["id", "date", "price_class", "price_class_id"])
y = train[TARGET]
```

## Rules

**Students 3 and 4 (pipeline, models, tuning)**
1. Imputation, encoding and scaling go inside a `Pipeline` / `ColumnTransformer` and are fitted **per CV training fold**.
2. Cross-validate with `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)` and `groups=train["id"]`. A plain `StratifiedKFold` can put the same house in both the training and the validation part of a fold (the data has repeated ids).
3. Drop `id` and `date` (identifier columns) and **only one** of `price_class` / `price_class_id` from the features.
4. Do not load `*_diagnostics.csv` into a model.
5. Touch `test.csv` once, after the model choice is final.
6. Report the Zero-R baseline and the adjacent-class error rate next to each model (reason: `docs/target_definition.md` section 4).

**Student 1 (EDA and tests)**
- Use `cleaned.csv` to describe the raw data (missingness, distributions). For anything that informs modelling decisions or the target (for example the chi-square test against the class), use `train.csv`, so the test set stays unseen.
- Apply the same outlier rule as the data stage (`docs/data_dictionary.md` section 6), or state clearly if a figure shows the unfiltered data.

**Student 5 (backend)**
- The class labels and their order are in `target_params.json` (`class_labels`). Do not hard-code a second copy.
- To display "comparable median price" for a house, reuse `data_prep.lookup_peer_median(df, params)` with the frozen parameters.
- Use `example_houses.json` as a first end-to-end test of `/predict`.

**Student 6 (front end)**
- Labels shown to the user must equal `class_labels` in `target_params.json`. If the UI wording needs to differ, change `CLASS_LABELS` in `src/config.py` together with Student 2, not in the front end alone.
- `example_houses.json` holds real rows; the `input` object carries every feature column, so map it to the form fields you actually expose.
- The section for the report is generated at `docs/generated/report_section_data_and_target.md`.

## If something has to change after the freeze

Tell Student 2. Change `src/config.py`, re-run `python src/data_prep.py`, commit the regenerated files, and everyone re-runs their notebooks. Never edit `train.csv` or `test.csv` by hand.
