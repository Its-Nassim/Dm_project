# M4 — Entraînement et optimisation des modèles

## Contenu

- `notebook/M4_decision_tree.ipynb` : notebook principal (6 modèles comparés + tuning + export)
- `notebook/M4_load_test.ipynb` : test de rechargement du `.joblib` (à créer/relancer)
- `model/house_model.joblib` : pipeline gagnant (non versionné — régénéré par le notebook)
- `docs/csv/` : tableaux de résultats
- `docs/figures/` : figures
- `docs/report/M4_report_section.md` : section rapport

## Utilisation

```bash
pip install -r requirements.txt
# lancer notebook/M4_decision_tree.ipynb de bout en bout
# lancer notebook/M4_load_test.ipynb pour vérifier le rechargement