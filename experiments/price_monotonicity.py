"""La classe predite monte-t-elle toujours quand le prix monte ?

La regle de M2 est croissante par construction : a logement identique, un prix plus eleve ne peut
pas donner une classe plus basse. Rien n'impose cette propriete au SVM. On fait varier le prix de
1 000 logements du test, de 0,4 a 2,2 fois le prix reel, et on compte les retours en arriere.

    python experiments/price_monotonicity.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "complements"))

from housing.predictor import Predictor  # noqa: E402

N_HOUSES, SEED = 1000, 42
FACTORS = np.linspace(0.4, 2.2, 121)


def main() -> None:
    predictor = Predictor.load()
    houses = pd.read_csv(ROOT / "m3-preprocessing/data/split/X_test.csv", dtype={"zipcode": str})
    houses = houses.sample(N_HOUSES, random_state=SEED)
    rows = []
    for index, house in zip(houses.index, houses.to_dict("records")):
        classes = predictor.predict_over_prices(house, FACTORS * house["price"])
        drops = np.flatnonzero(np.diff(classes) < 0)
        rows.append({"ligne_test": index, "reculs": len(drops),
                     "premier_recul_facteur": FACTORS[drops[0] + 1] if len(drops) else np.nan,
                     "part_grille_incoherente": float((classes < np.maximum.accumulate(classes)).mean())})
    result = pd.DataFrame(rows)
    result.round(4).to_csv(ROOT / "experiments/results/price_monotonicity.csv", index=False)
    concerned = result[result["reculs"] > 0]
    print(f"{len(concerned)} logements sur {len(result)} ({len(concerned) / len(result):.1%}) "
          f"ont au moins un recul ; part moyenne de la grille concernee : "
          f"{concerned['part_grille_incoherente'].mean():.1%}")


if __name__ == "__main__":
    main()
