"""Contrôle des explications et des limites de prix affichées par l'application.

Sur un échantillon de logements de test :
- effet moyen (en valeur absolue) de chaque groupe de variables, d'après les valeurs de Shapley ;
- écart entre la limite de prix raisonnable du modèle et celle de la règle de M2.

    python experiments/advice_summary.py        # environ trois minutes
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "complements"))

from housing.config import EXTRA_RESULTS  # noqa: E402
from housing.datasets import load_houses, load_test_houses  # noqa: E402
from housing.explain import GROUPS, explain, typical_house  # noqa: E402
from housing.negotiation import price_guide  # noqa: E402
from housing.peers import PeerReference  # noqa: E402
from housing.predictor import Predictor  # noqa: E402

N_HOUSES, SEED = 300, 42


def main() -> None:
    predictor, peers = Predictor.load(), PeerReference.load()
    typical = typical_house(load_houses())
    sample = load_test_houses().sample(N_HOUSES, random_state=SEED)

    effects, limits = [], []
    for _, row in sample.iterrows():
        house = row.to_dict()
        result = explain(predictor, house, typical)
        effects.append({**result.contributions, "ecart": result.score - result.base})
        guide = price_guide(predictor, peers, house)
        limits.append({"limite_regle": guide.rule_high, "limite_modele": guide.model_high})

    effects = pd.DataFrame(effects)
    gap = (effects[list(GROUPS)].sum(axis=1) - effects["ecart"]).abs().max()
    summary = (effects[list(GROUPS)].abs().mean().rename("effet_absolu_moyen")
               .rename_axis("groupe").reset_index().sort_values("effet_absolu_moyen", ascending=False))
    summary["part"] = summary["effet_absolu_moyen"] / summary["effet_absolu_moyen"].sum()
    summary.round(4).to_csv(EXTRA_RESULTS / "shapley_summary.csv", index=False)
    print(summary.round(3).to_string(index=False))
    print(f"Écart maximal entre la somme des effets et l'écart total : {gap:.1e}")

    limits = pd.DataFrame(limits)
    ratio = (limits["limite_modele"].astype(float) / limits["limite_regle"] - 1) * 100
    table = pd.DataFrame({
        "logements": [N_HOUSES], "modele_refuse_la_mediane": [int(ratio.isna().sum())],
        "ecart_median_pct": [ratio.median()], "ecart_absolu_median_pct": [ratio.abs().median()],
        "part_a_moins_de_10_pct": [float((ratio.abs() <= 10).mean())],
        "part_modele_plus_bas": [float((ratio < 0).mean())],
        "ecart_min_pct": [ratio.min()], "ecart_max_pct": [ratio.max()]})
    table.round(3).to_csv(EXTRA_RESULTS / "price_limits.csv", index=False)
    print(table.round(3).T.to_string(header=False))
    assert np.isfinite(gap) and gap < 1e-9


if __name__ == "__main__":
    main()
