# Requirements traceability


**Status key**
- **READY** = implemented and tested, waiting only for the real dataset to be run (see "How to close the gaps" below).
- **PENDING (Sn)** = belongs to Student *n*; nothing delivered yet.
- **TEAM** = needs everyone, not a file.

Update the "Status" column in the same commit as the work it describes.

| Criterion (Req) | Evidence file(s) | Owner | Status |
|---|---|---|---|
| Raw dataset >= 10,000 rows and >= 10 attributes (1.1) | `data/raw/kc_house_data.csv`; `src/data_prep.py` (refuses to run if the check fails); `docs/generated/data_audit_report.md`; `docs/data_dictionary.md` section 1 | S2 | READY (needs the raw file) |
| Raw vs cleaned counts documented and script-generated (1.1) | `docs/data_dictionary.md` (counts block rewritten by the script); `data/processed/pipeline_report.json` | S2 | READY |
| Missing-value audit and policy (1.1) | `docs/generated/data_audit_report.md` section 2; `docs/data_dictionary.md` section 5 | S2 (audit, policy) / S3 (imputation in `Pipeline`) | Audit READY; imputation PENDING (S3) |
| Outlier rule, training data only, rows affected reported (1.1) | `src/data_prep.py` (`fit_outlier_fences`); `docs/data_dictionary.md` section 6; `docs/generated/report_section_data_and_target.md` | S2 | READY |
| Categorical encoding (1.1) | `docs/data_dictionary.md` (roles; `zipcode` kept as a 5-digit string); encoder in `src/pipeline.py` | S3 | PENDING (S3) |
| Scaling / normalisation (1.1) | `src/pipeline.py` (fitted inside CV folds) | S3 | PENDING (S3) |
| Leakage prevention (1.1) | `docs/target_definition.md` section 3; `src/data_prep.py` (`split_train_test`, `verify_integrity`); `tests/test_data_prep.py` | S2 (split, target) / S3, S4 (fit inside CV, group by `id`) | Split and target READY; CV side PENDING (S3, S4) |
| EDA: descriptive stats, missingness, distributions, categories, correlations (1.2) | `notebooks/02_eda_stats.ipynb`; `public/eda/` | S1 | PENDING (S1) |
| >= 2 statistical tests, adequacy justified (1.2) | `notebooks/02_eda_stats.ipynb` | S1 | PENDING (S1) |
| Interactive EDA dashboard, 6 elements incl. a filter (2.2) | `src/eda_service.py`; endpoint in `src/app.py`; UI in `frontend/` | S1, S5, S6 | PENDING |
| Track and algorithms: Zero-R, K-NN, Trees/RF, Naive Bayes, SVM (1.3) | `src/models.py`; `notebooks/03_modeling.ipynb` | S4 | PENDING (S4) |
| Track appropriateness: price converted to a category, justified (1.3) | `docs/target_definition.md` sections 1 and 4; report section "Data and target" | S2 | READY |
| Baseline and model comparison (1.3 / 1.5) | `src/models.py`, `src/evaluate.py` | S3, S4 | PENDING |
| Tuning: Grid/RandomizedSearchCV, K >= 5, every tunable model (1.4) | `src/models.py`; `notebooks/03_modeling.ipynb` | S4 | PENDING (S4) |
| Metrics: comparison table, confusion matrices, ROC-AUC, P/R/F1 (1.5) | `src/evaluate.py` | S3 | PENDING (S3) |
| Application, local run, `src/app.py` (2.1) | `src/app.py`; `requirements.txt` | S5 | PENDING (S5) |
| Dataset > 100 MB hosting rule (2.1) | `src/data_prep.py` prints a warning and records `exceeds_hosting_limit` in `pipeline_report.json` | S2 | READY (needs the raw file) |
| Real-time prediction (2.3) | `src/app.py`, `frontend/`; example houses in `data/processed/example_houses.json` | S5, S6 | PENDING; example input READY (S2) |
| Repository structure and `requirements.txt` (3.1) | `data/`, `notebooks/`, `docs/`, `src/`, `requirements.txt` (this package); `frontend/` (S6 moves the React code) | S2 (tree), S6 (`frontend/`), S5 (pins versions) | Tree READY; `frontend/` PENDING (S6) |
| Individual commits for all six (3.2) | Git history | TEAM | Check with `git shortlog -sne --all`; every student commits under their own account |
| Report `docs/Rapport_MiniProject.pdf` (4.1) | `docs/generated/report_section_data_and_target.md` (S2's section) | S6 assembles | S2 section READY; assembly PENDING (S6) |
| README: install guide, role matrix, key results (4.2) | `README.md` | S6 | PENDING (S6) |
| ML/LLM restriction | none from S2 | S6 (content `grep`, M6doc section 7) | PENDING (S6) |
| Submission rules and registration email | none (an action, not a file) | S2 (coordination) | TEAM: confirm the registration was sent and the final deadline |

## How to close the gaps S2 can close

1. Put `kc_house_data.csv` in `data/raw/` (see `data/raw/README.md`).
2. Run `python src/data_prep.py`, then `python tests/test_data_prep.py`.
3. Commit `data/processed/` and the regenerated `docs/` files.
4. Change the READY rows above that depend on the raw file to **DONE** and add the commit hash in the Evidence column.
5. Run `git ls-tree -r --name-only origin/main`, `git branch -a` and `git shortlog -sne --all` once and note the result here (these close the "not verifiable" repo items).
