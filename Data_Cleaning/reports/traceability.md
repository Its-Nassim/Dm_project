# Requirements traceability

Every evidence path below exists in the repository. Status is **DONE** when the artefact is present and tested, **PARTIAL** when the module exists but is still being integrated, and **TEAM** for actions that are not a file.

Update the Status column in the same commit as the work it describes.

| Criterion (Req) | Evidence file(s) | Owner | Status |
|---|---|---|---|
| Raw dataset >= 10,000 rows and >= 10 attributes (1.1) | `Data_Cleaning/data/raw/usa_house_data.csv` (21,613 x 21); `Data_Cleaning/notebooks/01_data_exploration.ipynb` | M1 | DONE |
| Raw vs cleaned counts documented and reproducible (1.1) | `Data_Cleaning/reports/data_dictionary.md` section 1; `Data_Cleaning/notebooks/02_data_cleaning.ipynb`; `Data_Cleaning/reports/data_cleaning_report.xlsx` | M1 | DONE |
| Missing-value audit and policy (1.1) | `Data_Cleaning/src/validation.py` (`validate_cleaned_data`); `Data_Cleaning/src/preprocessing.py` (`SimpleImputer` inside the pipeline); `Data_Cleaning/reports/data_dictionary.md` section 5 | M1 (audit) / M3 (imputation) | DONE |
| Invalid-value and duplicate rules, rows removed reported (1.1) | `Data_Cleaning/src/cleaning.py` (`drop_duplicates`, `remove_impossible_rows`); `Data_Cleaning/reports/data_dictionary.md` section 6; `tests/test_data_cleaning.py` | M1 | DONE |
| Kept edge cases explained (6 without bedroom, 3 without bathroom, 5 identical rows with distinct ids) | `Data_Cleaning/reports/data_dictionary.md` section 8; `tests/test_data_cleaning.py` | M1 | DONE |
| Categorical encoding of `zipcode`, kept as a 5-digit text category (1.1) | `Data_Cleaning/src/preprocessing.py` (`build_preprocessor`); `Data_Cleaning/reports/data_dictionary.md` sections 3-4 | M1 / M3 | DONE |
| Scaling / normalisation fitted inside CV folds (1.1) | `Data_Cleaning/src/preprocessing.py` (`build_pipeline`); `m3-preprocessing/src/m3_tools.py` | M3 | DONE |
| Leakage prevention: target-derived columns excluded (1.1) | `Data_Cleaning/src/preprocessing.py` (`prepare_features`, `build_preprocessor`); `Target_creation/data/labeled/target_helpers.csv`; `Data_Cleaning/reports/target_definition.md` section 4 | M1 / M2 | DONE |
| EDA: descriptive stats, missingness, distributions, correlations (1.2) | `Data_Cleaning/notebooks/01_data_exploration.ipynb`; `Data_Cleaning/reports/figures/`; `notebooks/experiences_complementaires.ipynb` | M1 | DONE |
| >= 2 statistical tests, adequacy justified (1.2) | `notebooks/tests_statistiques_cible.ipynb`; `experiments/target_tests.py`; `experiments/results/target_association.csv` | M1 / extras | DONE |
| Interactive EDA dashboard (2.2) | `complements/app.py`; `complements/housing/views/exploration.py`, `analysis.py` | extras | DONE |
| Track and algorithms: Zero-R, K-NN, Trees/RF, Naive Bayes, SVM (1.3) | `m4-decision-tree/src/m4_core.py`; `m4-decision-tree/results/`; `docs/Rapport_MiniProject.pdf` | M4 | DONE |
| Target appropriateness: price converted to an ordered category, justified (1.3) | `Target_creation/data/labeled/target_definition.md`; `Target_creation/docs/report/M2_target_creation_report_section.md`; `Data_Cleaning/reports/target_definition.md` | M2 | DONE |
| Baseline and model comparison (1.3 / 1.5) | `m4-decision-tree/results/final_comparison.csv`, `default_benchmark.csv`; `experiments/rule_baseline.py` | M4 | DONE |
| Tuning: Grid/RandomizedSearchCV, K >= 5, every tunable model (1.4) | `m4-decision-tree/scripts/run_experiments.py`; `m4-decision-tree/results/cv_*.csv`, `best_*.csv` | M4 | DONE |
| Metrics: comparison table, confusion matrices, ROC-AUC, P/R/F1 (1.5) | `m4-decision-tree/results/` (`cm_*`, `report_*`, `final_per_class.csv`); `m4-decision-tree/docs/tables/` | M4 | DONE |
| Application, local run (2.1) | `src/app.py`; `complements/app.py`; `README.md`; `requirements.txt` | M5 / extras | DONE |
| Real-time prediction (2.3) | `m5-backend/app.py`, `m5-backend/house_api/`; `Frontend/`; `Target_creation/data/labeled/example_houses.csv` | M5 / M6 | DONE |
| Backend API and validation (2.1 / 2.3) | `m5-backend/docs/API.md`; `m5-backend/house_api/validation.py`; `m5-backend/tests/` | M5 | DONE |
| Repository structure and `requirements.txt` (3.1) | `Data_Cleaning/`, `Target_creation/`, `m3-preprocessing/`, `m4-decision-tree/`, `m5-backend/`, `Frontend/`, `complements/`, `experiments/`, `tests/`, `requirements.txt` | TEAM | DONE |
| Automated tests and CI (3.2) | `tests/`; `m4-decision-tree/tests/`; `m5-backend/tests/`; `Frontend/src/**/*.test.js`; `.github/workflows/tests.yml` | TEAM | DONE |
| Individual commits for all six (3.2) | Git history; `git shortlog -sne --all` | TEAM | Check per student |
| Report `docs/Rapport_MiniProject.pdf` (4.1) | `docs/Rapport_MiniProject.pdf`; `Target_creation/docs/report/`, `m3-preprocessing/docs/report/`, `m4-decision-tree/docs/report/`, `m5-backend/docs/report/` | M6 assembles | DONE |
| README: install guide, role matrix, key results (4.2) | `README.md`; `Data_Cleaning/README.md`; `Target_creation/README.md`; `m3-preprocessing/README.md`; `m4-decision-tree/README.md`; `m5-backend/README.md`; `Frontend/README.md` | TEAM | DONE |
| ML/LLM restriction | M6 content check; no ML/LLM dependency in the application code | M6 | DONE |
| Submission rules and registration email | none (an action, not a file) | TEAM | Confirm the registration was sent and the final deadline |

## How to keep this table true

1. Do not cite a file that is not committed. The four M1 reports now point only to files under `Data_Cleaning/`, `Target_creation/`, `m3-preprocessing/`, `m4-decision-tree/`, `m5-backend/`, `Frontend/`, `complements/`, `experiments/`, `tests/` and `docs/`.
2. After changing cleaning logic, re-run `02_data_cleaning.ipynb`, then `python -m pytest` from the repository root, and update the counts in `data_dictionary.md`.
3. The target figures (class counts, thresholds) must match `Target_creation/data/labeled/target_definition.md`; `Data_Cleaning/reports/target_definition.md` only restates them.
4. Run `git ls-tree -r --name-only origin/main`, `git branch -a` and `git shortlog -sne --all` once before submission and note the result here.
