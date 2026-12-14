# Target definition: `price_category`

The target is owned by M2. The single source of truth is `Target_creation/data/labeled/target_definition.md`, produced by `Target_creation/notebooks/M2_target_creation.ipynb` and summarised in `Target_creation/docs/report/M2_target_creation_report_section.md`. This document only restates it so the M1 reports point to the same definition; if the two ever disagree, the M2 files win.

## 1. The question and why it is a classification task

The application answers: *is this asking price low, fair or high compared with similar houses?* That is an ordered category, not a number, and the course page accepts classification for this track. The class is therefore built from `price`; the choice is justified in the M2 report section.

## 2. Definition (5 steps, applied to `house_clean.csv`)

1. **Comparable price:** price per square foot, `price_per_sqft = price / sqft_living`.
2. **Peer group:** same `zipcode` (70 ZIP codes) and same living-area band, where `sqft_living` is cut into 3 bands of equal size with `pd.qcut`. This gives 210 groups, from 3 to 343 listings (median 85).
3. **Peer median:** median `price_per_sqft` of the peer group. A group with fewer than **30** listings falls back to the median of its `zipcode`; a ZIP code with fewer than 30 listings would fall back to the global median. In the current data 15 groups (254 listings, 1.2%) use the ZIP-code fallback and the global fallback is never needed.
4. **Ratio:** `ratio = price_per_sqft / peer_median`.
5. **Class:** the ratio is cut at the fixed thresholds **0.85 / 1.15 / 1.40**, giving four ordered classes.

| id | Label (as used by M2/M4/M6) | Rule | Listings | Share |
|---|---|---|---|---|
| 0 | Cheaper than average | `ratio < 0.85` | 4,076 | 19.0% |
| 1 | Reasonable price | `0.85 <= ratio < 1.15` | 12,559 | 58.6% |
| 2 | Over priced | `1.15 <= ratio < 1.40` | 3,426 | 16.0% |
| 3 | Too over priced | `ratio >= 1.40` | 1,367 | 6.4% |

The label wording must be identical everywhere it is displayed. `Target_creation/data/labeled/feature_options.json` carries the values and ranges used by the form; `Target_creation/data/labeled/example_houses.csv` (and `example_houses_explained.csv`) provides one real example per class.

## 3. Why these groups and thresholds

- ZIP code alone explains about 61% of the variance of `log(price_per_sqft)`; adding 3 size bands raises it to about 67%.
- A band of +/-15% around the peer median (thresholds 0.85 and 1.15) is called "reasonable". The central half of the ratios lies between 0.885 and 1.129, so the band covers slightly more than the core of the distribution.
- The 1.40 threshold separates "over priced" from "too over priced": it is the 93.6th percentile and leaves 1,367 listings in class 3, enough for a model to learn it.
- Bedroom count was rejected as a grouping variable: it would create 951 groups and put 25.3% of the listings in groups smaller than 30, too small for a stable median.

The thresholds are a design choice, not a measured truth. The sensitivity analysis in the M2 report section shows how the class shares move with other thresholds.

## 4. Leakage reasoning and known limitation

- `price`, `sqft_living` and `zipcode` are both model inputs and ingredients of the target. A flexible model can therefore partly rediscover the construction rule instead of learning market behaviour.
- The auxiliary columns that define the target (`price_per_sqft`, `size_bucket`, `peer_median`, `peer_level`, `ratio`) are physically separated into `Target_creation/data/labeled/target_helpers.csv` and are **never** model inputs. `price_category` is the label (`y`).
- `price_per_sqft` also exists in `Data_Cleaning/data/processed/house_clean.csv`, but it is target-derived: `prepare_features` in `Data_Cleaning/src/preprocessing.py` drops `price` and `price_per_sqft`, and `build_preprocessor` refuses features that still contain them.
- Indicative check reported by M2: a depth-12 tree reaches 66.9% accuracy (macro F1 0.543) with `price`, and 58.8% (macro F1 0.398) without it. Zero-R is 58.6% accuracy (macro F1 0.185). These figures are indicative, not the final M4 model.

## 5. What M1 does and does not do

- M1 (`Data_Cleaning/`) only normalises, validates and exports `Data_Cleaning/data/processed/house_clean.csv` (21,428 rows x 17 columns). It does **not** create any class and does not drop further rows for the target.
- M2 (`Target_creation/`) applies the definition above to that file and writes `Target_creation/data/labeled/house_labeled.csv` (21,428 rows, original features + `price_category`).
- M3/M4 must load `house_labeled.csv` with `dtype={"zipcode": str}`, drop `price_category` from the features, and must not load `target_helpers.csv`.

## 6. Change control

Changing the peer definition, the size bands, the minimum group size or the thresholds changes every label and therefore every metric, figure and example in the report. Any change must be made in `Target_creation/notebooks/M2_target_creation.ipynb` and `Target_creation/data/labeled/target_definition.md` first, regenerated for everyone, and announced to M1, M3, M4, M5 and M6 before any model is re-run.
