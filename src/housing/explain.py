"""Explication d'une prédiction par les valeurs de Shapley.

Les 15 variables sont réunies en 7 groupes. On part d'un logement typique du comté et on remplace
ses caractéristiques par celles du logement étudié, dans tous les ordres possibles (2^7 = 128
combinaisons). La contribution d'un groupe est son effet moyen sur le niveau de prix. Le calcul est
exact : la somme des contributions est égale à l'écart entre les deux logements.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import factorial

import numpy as np
import pandas as pd

from .predictor import Predictor

GROUPS = {
    "Prix demandé": ["price"],
    "Quartier": ["zipcode"],
    "Surface habitable": ["sqft_living", "sqft_above", "sqft_basement"],
    "Terrain": ["sqft_lot"],
    "Pièces et étages": ["bedrooms", "bathrooms", "floors"],
    "Qualité et vue": ["grade", "condition", "view", "waterfront"],
    "Âge et rénovation": ["yr_built", "renovated"],
}


@dataclass(frozen=True)
class Explanation:
    """Niveau de prix (0 à 3) du logement typique, du logement étudié, et effet de chaque groupe."""

    base: float
    score: float
    contributions: dict[str, float]

    def strongest(self, sign: int, minimum: float = 0.05) -> list[str]:
        """Groupes qui poussent vers le haut (+1) ou vers le bas (-1), du plus fort au plus faible."""
        kept = [(abs(v), name) for name, v in self.contributions.items() if v * sign >= minimum]
        return [name for _, name in sorted(kept, reverse=True)]


def typical_house(houses: pd.DataFrame) -> dict:
    """Logement médian du comté, dans le code postal au prix au pied carré le plus proche du médian."""
    features = [c for group in GROUPS.values() for c in group]
    house = houses[[c for c in features if c != "zipcode"]].median().to_dict()
    # Les surfaces doivent rester cohérentes entre elles
    house["sqft_above"] = house["sqft_living"] - house["sqft_basement"]
    by_zip = houses.groupby("zipcode")["price_per_sqft"].median()
    house["zipcode"] = (by_zip - houses["price_per_sqft"].median()).abs().idxmin()
    return house


def explain(predictor: Predictor, house: dict, reference: dict) -> Explanation:
    """Valeurs de Shapley exactes des groupes de variables."""
    names, n = list(GROUPS), len(GROUPS)
    masks = np.arange(2 ** n)
    frame = pd.DataFrame([reference] * len(masks))
    for j, name in enumerate(names):
        chosen = (masks >> j) & 1 == 1
        for column in GROUPS[name]:
            frame[column] = np.where(chosen, house[column], reference[column])
    values = predictor.price_level(frame)

    sizes = np.array([bin(m).count("1") for m in masks])
    contributions = {}
    for j, name in enumerate(names):
        without = masks[(masks >> j) & 1 == 0]
        weights = np.array([factorial(s) * factorial(n - s - 1) / factorial(n)
                            for s in sizes[without]])
        gains = values[without | (1 << j)] - values[without]
        contributions[name] = float(weights @ gains)
    return Explanation(base=float(values[0]), score=float(values[-1]), contributions=contributions)
