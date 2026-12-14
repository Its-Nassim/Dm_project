"""H6 - Le modele se generalise-t-il a des codes postaux inconnus ?

M4 a mesure ce point sur une seule partition groupee. Ici, les 70 codes postaux du
jeu d'apprentissage sont repartis en cinq plis : chaque code postal sert une fois
au test sans avoir ete vu pendant l'apprentissage. On obtient une moyenne et un
ecart-type, comparables a la validation croisee stratifiee habituelle.

Le jeu de test officiel n'est jamais utilise.

    python experiments/grouped_zipcode_cv.py
"""
from __future__ import annotations

import pandas as pd
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_validate

from common import (RANDOM_STATE, RESULTS, final_svm, final_tree, load_split,
                    make_model_pipeline)

SCORING = {"accuracy": "accuracy", "f1_macro": "f1_macro",
           "balanced_accuracy": "balanced_accuracy"}


def main() -> None:
    X, _, y, _ = load_split()
    models = {"SVM": final_svm(), "Arbre elague": final_tree(),
              "Zero-R": make_model_pipeline("Zero-R")}
    protocols = {
        "codes postaux connus": (
            StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE), None),
        "codes postaux inconnus": (GroupKFold(5), X["zipcode"]),
    }
    folds = []
    for protocol, (cv, groups) in protocols.items():
        for name, model in models.items():
            res = cross_validate(model, X, y, cv=cv, groups=groups, scoring=SCORING,
                                 n_jobs=5)
            for k in range(5):
                folds.append({"protocole": protocol, "modele": name, "pli": k + 1,
                              **{m: res[f"test_{m}"][k] for m in SCORING}})
            print(protocol, name, res["test_f1_macro"].round(3), flush=True)

    folds = pd.DataFrame(folds)
    summary = (folds.groupby(["protocole", "modele"], sort=False)[list(SCORING)]
               .agg(["mean", "std"]))
    summary.columns = ["_".join(c) for c in summary.columns]
    RESULTS.mkdir(exist_ok=True)
    folds.round(5).to_csv(RESULTS / "grouped_zipcode_folds.csv", index=False)
    summary.round(5).to_csv(RESULTS / "grouped_zipcode_summary.csv")
    print(summary.round(3).to_string())


if __name__ == "__main__":
    main()
