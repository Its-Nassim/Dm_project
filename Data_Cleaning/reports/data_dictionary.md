# Data dictionary


```bash
python src/data_prep.py
```

## 1. Row and column counts

<!-- COUNTS:START -->
_Not generated yet. Place `kc_house_data.csv` in `data/raw/` and run `python src/data_prep.py`;
this block is then rewritten automatically with the real counts._
<!-- COUNTS:END -->

Full audit (missingness, duplicates, per-rule removals, integrity checks): `docs/generated/data_audit_report.md`.

## 2. Provenance

- Source: Kaggle, *House Sales in King County, USA* (house sales in King County, Washington, which includes Seattle). The project README cites this dataset.
- Expected file: `kc_house_data.csv`, 21 columns (listed below).
- The exact sale-date range of the file used is printed in `docs/generated/data_audit_report.md`.
- Column meanings below follow the public dataset description. **Verify them against the Kaggle page before the oral defence**; this file is the team's reference, not the source of truth.

## 3. Columns of the raw file

"Role" says how a column may be used. **Identifier** = never a model input. **Input** = allowed model feature.

| Column | Type after cleaning | Meaning | Role | Note for the pipeline (Student 3) |
|---|---|---|---|---|
| `id` | integer | House identifier. The same id repeats when a house was sold more than once. | Identifier | Use as the **group** in cross-validation (`StratifiedGroupKFold`), never as a feature. |
| `date` | text `YYYY-MM-DD` | Sale date. Raw format is `YYYYMMDDT000000`. | Identifier (optional feature source) | Year/month may be derived; fit nothing on it globally. |
| `price` | integer, USD | Sale price. | Input by design (see `docs/target_definition.md`) and the quantity the target is built from | Strongly right-skewed: log-scale views in EDA; scaling inside the pipeline. |
| `bedrooms` | integer | Number of bedrooms. | Input | Values `> 20` or the combination 0 bedrooms + 0 bathrooms are treated as data errors and removed. |
| `bathrooms` | decimal | Bathrooms; fractions encode partial baths (e.g. 0.75). | Input | Keep numeric. |
| `sqft_living` | integer | Interior living area (sq ft). | Input; also defines the **peer size band** | |
| `sqft_lot` | integer | Lot area (sq ft). | Input | Very heavy tail: use log scale. |
| `floors` | decimal | Number of floors (halves exist). | Input | |
| `waterfront` | 0/1 | Property on the waterfront. | Input (binary) | |
| `view` | 0-4 | Rating of the view. | Input (ordinal) | Treat as categorical or ordinal; document the choice. |
| `condition` | 1-5 | Overall condition rating. | Input (ordinal) | Same. |
| `grade` | 1-13 | Construction and design quality grade. | Input (ordinal) | Same. |
| `sqft_above` | integer | Living area above ground. | Input | Collinear with `sqft_living`. |
| `sqft_basement` | integer | Basement area. | Input | A `?` in the raw file is converted to missing. |
| `yr_built` | integer | Year built. | Input | |
| `yr_renovated` | integer | Year renovated; **`0` means never renovated**, not missing. | Input | Consider a "was renovated" flag. |
| `zipcode` | **text, 5 digits** | ZIP code. | Input (category) and defines the **peer group** | A category, not a quantity: never scale it. Read CSVs with `dtype={"zipcode": str}`. |
| `lat`, `long` | decimal | Coordinates. | Input | |
| `sqft_living15`, `sqft_lot15` | integer | Living / lot area of the 15 nearest neighbours. | Input | |

## 4. Columns added by the data stage

| Column | File | Meaning |
|---|---|---|
| `price_class_id` | `train.csv`, `test.csv` | **Target.** 0 = well below comparable ... 3 = well above comparable. |
| `price_class` | `train.csv`, `test.csv` | Same target as text. Provide only one of the two to a model. |
| `peer_median`, `price_ratio`, `peer_level` | `*_diagnostics.csv` only | Built from the price and the peer median, so they **define** the target. Never a model input. Kept in separate files precisely so they cannot be loaded by accident. |

## 5. Missing-value policy

1. Rows missing `id`, `date`, `price`, `sqft_living` or `zipcode` are dropped (they cannot be labelled or assigned to a peer group).
2. Any other missing value is **left in place** by the data stage. Imputation statistics must be learned **inside each CV training fold**, otherwise validation rows leak into them. That is Student 3's `Pipeline`.
3. Suggested starting point for Student 3 (a recommendation, not a decision): median for numeric columns, most-frequent for categorical ones. Document the final choice per column.
4. The raw file is expected to contain few or no missing values; the audit report lists the real counts, and the pipeline must work either way.

## 6. Outlier policy

- **Data errors** (impossible or placeholder values) are removed from all rows before the split. Rules and per-rule counts are in the audit report.
- **Statistical outliers** are removed from the **training set only**: a value is an outlier if it lies outside Q1 - 3 x IQR or Q3 + 3 x IQR of `log1p(x)` for `price`, `sqft_living` or `sqft_lot`, with the fences learned from training rows. The test set is never filtered. The number of rows affected is in the audit report and in the "Data and target" report section.
