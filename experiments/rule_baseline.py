"""Le modèle fait-il mieux que la règle de M2, appliquée sans apprentissage automatique ?

La classe dépend du rapport entre le prix au pied carré et la médiane du groupe. On mesure donc :

1. la formule seule, avec des médianes calculées sur les logements d'apprentissage uniquement ;
2. les cinq modèles de M4, avec leurs réglages, sans puis avec ce rapport comme variable ;
3. les mêmes comparaisons sur des codes postaux inconnus, où la formule n'a pas de médiane locale.

Les médianes sont recalculées dans chaque pli : le logement évalué n'y participe jamais.

    python experiments/rule_baseline.py
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from common import RANDOM_STATE, RESULTS, ROOT, load_split, make_model_pipeline

THRESHOLDS = (0.85, 1.15, 1.40)  # seuils de la cible (M2)
MIN_GROUP = 30                   # taille minimale d'un groupe de comparaison (M2)
RATIO = "peer_ratio"
M4_RESULTS = ROOT / "m4-decision-tree" / "results"
MODELS = {"SVM": "best_svm.csv", "Decision Tree": "best_decision_tree.csv",
          "Random Forest": "best_random_forest.csv", "KNN": "best_knn.csv",
          "GaussianNB": "best_gaussiannb.csv"}
SCORING = {"accuracy": "accuracy", "f1_macro": "f1_macro"}


class PeerRatio(TransformerMixin, BaseEstimator):
    """Ajoute le rapport entre le prix au pied carré et la médiane des logements comparables.

    Même définition que M2 : code postal et tiers de surface ; puis code postal seul si le groupe
    a moins de 30 logements ; puis médiane générale. La classe ``y`` n'est jamais utilisée.
    """

    def fit(self, X, y=None):
        price = X["price"] / X["sqft_living"]
        self.edges_ = X["sqft_living"].quantile([1 / 3, 2 / 3]).to_numpy()
        groups = price.groupby([X["zipcode"], self._bucket(X)]).agg(["median", "size"])
        zipcodes = price.groupby(X["zipcode"]).agg(["median", "size"])
        self.group_medians_ = groups.loc[groups["size"] >= MIN_GROUP, "median"]
        self.zipcode_medians_ = zipcodes.loc[zipcodes["size"] >= MIN_GROUP, "median"]
        self.median_ = float(price.median())
        return self

    def transform(self, X):
        keys = pd.MultiIndex.from_arrays([X["zipcode"], self._bucket(X)])
        median = pd.Series(self.group_medians_.reindex(keys).to_numpy(), index=X.index)
        median = median.fillna(X["zipcode"].map(self.zipcode_medians_)).fillna(self.median_)
        return X.assign(**{RATIO: X["price"] / X["sqft_living"] / median})

    def _bucket(self, X) -> np.ndarray:
        return np.searchsorted(self.edges_, X["sqft_living"], side="left")


class PeerRule(ClassifierMixin, BaseEstimator):
    """La formule de M2 : le rapport est comparé aux trois seuils, rien d'autre n'est appris."""

    def fit(self, X, y):
        self.ratio_ = PeerRatio().fit(X)
        self.classes_ = np.unique(y)
        return self

    def predict(self, X):
        return np.searchsorted(THRESHOLDS, self.ratio_.transform(X)[RATIO], side="right")


def tuned_model(name: str, with_ratio: bool) -> Pipeline:
    """Modèle avec les réglages retenus par M4 ; seule la variable ajoutée change."""
    params = json.loads(pd.read_csv(M4_RESULTS / MODELS[name])["best_params"].iloc[0])
    if name == "SVM":
        params["clf__cache_size"] = 400  # même résultat, moins de mémoire en parallèle
    model = make_model_pipeline(name).set_params(**params)
    if not with_ratio:
        return model
    prep = clone(model.named_steps["prep"])
    prep.transformers = [(step, transformer, [*columns, RATIO] if step == "num" else columns)
                         for step, transformer, columns in prep.transformers]
    return Pipeline([("ratio", PeerRatio()), ("prep", prep), ("clf", model.named_steps["clf"])])


def candidates() -> dict[tuple[str, str], BaseEstimator]:
    models = {("Formule seule", "rapport"): PeerRule()}
    for name in MODELS:
        models[name, "sans rapport"] = tuned_model(name, with_ratio=False)
        models[name, "avec rapport"] = tuned_model(name, with_ratio=True)
    return models


def main() -> None:
    X, X_test, y, y_test = load_split()
    protocols = {"codes postaux connus": (StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE), None),
                 "codes postaux inconnus": (GroupKFold(5), X["zipcode"])}
    rows, folds, predictions = [], [], {}
    for (name, variables), model in candidates().items():
        for protocol, (cv, groups) in protocols.items():
            res = cross_validate(model, X, y, cv=cv, groups=groups, scoring=SCORING, n_jobs=5)
            row = {"protocole": protocol, "modele": name, "variables": variables}
            for metric in SCORING:
                scores = res[f"test_{metric}"]
                row |= {f"cv_{metric}_mean": scores.mean(), f"cv_{metric}_std": scores.std(ddof=1)}
            folds += [{"protocole": protocol, "modele": name, "variables": variables, "pli": k + 1,
                       **{metric: res[f"test_{metric}"][k] for metric in SCORING}} for k in range(5)]
            if groups is None:
                pred = clone(model).fit(X, y).predict(X_test)
                predictions[name, variables] = pred
                row |= {"test_accuracy": accuracy_score(y_test, pred),
                        "test_f1_macro": f1_score(y_test, pred, average="macro")}
            rows.append(row)
            print(protocol, name, variables, f"{row['cv_f1_macro_mean']:.3f}", flush=True)
    pd.DataFrame(rows).round(5).to_csv(RESULTS / "rule_baseline.csv", index=False)
    pd.DataFrame(folds).round(5).to_csv(RESULTS / "rule_baseline_folds.csv", index=False)

    # La formule contre le SVM de M4, sur les mêmes logements de test (test de McNemar exact)
    rule = predictions["Formule seule", "rapport"] == y_test
    pairs = []
    for name, variables in [("SVM", "sans rapport"), ("Decision Tree", "avec rapport"),
                            ("SVM", "avec rapport")]:
        other = predictions[name, variables] == y_test
        only_rule, only_other = int((rule & ~other).sum()), int((~rule & other).sum())
        pairs.append({"concurrent": name, "variables": variables, "formule_seule_juste": only_rule,
                      "concurrent_seul_juste": only_other,
                      "mcnemar_p": binomtest(only_rule, only_rule + only_other).pvalue})
    pd.DataFrame(pairs).to_csv(RESULTS / "rule_mcnemar.csv", index=False, float_format="%.6g")

    # Où la formule se trompe-t-elle ? Distance entre le rapport et le seuil le plus proche
    ratio = PeerRatio().fit(X).transform(X_test)[RATIO].to_numpy()
    distance = np.abs(ratio[:, None] / np.array(THRESHOLDS) - 1).min(axis=1)
    print(f"\n{(~rule).sum()} erreurs de la formule ; distance au seuil : médiane "
          f"{np.median(distance[~rule]):.1%}, maximum {distance[~rule].max():.1%}")
    print(pd.DataFrame(rows).round(3).to_string())
    print(pd.DataFrame(pairs).to_string())


if __name__ == "__main__":
    main()
