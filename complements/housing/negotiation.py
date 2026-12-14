"""Repères de prix pour négocier : limites raisonnables et ventes comparables."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import THRESHOLDS
from .peers import PeerReference
from .predictor import Predictor

ROUND_TO = 1000          # les prix conseillés sont arrondis au millier
LARGEST_AREA = 10_000    # surface maximale essayée, en pieds carrés

# Caractéristiques qui rendent deux logements d'un même quartier comparables
SIMILARITY = ["sqft_living", "grade", "condition", "yr_built", "bathrooms", "view", "waterfront"]


@dataclass(frozen=True)
class PriceGuide:
    """Repères de prix d'un logement, en dollars."""

    low: int            # en dessous : moins cher que la moyenne
    median: int         # prix d'un logement semblable au prix médian
    rule_high: int      # dernier prix raisonnable selon la règle de M2
    model_high: int | None  # dernier prix raisonnable selon le SVM ; None s'il refuse déjà la médiane

    @property
    def high(self) -> int:
        """Limite prudente : la plus basse des deux."""
        return self.rule_high if self.model_high is None else min(self.rule_high, self.model_high)


def price_guide(predictor: Predictor, peers: PeerReference, house: dict) -> PriceGuide | None:
    """Limites du prix raisonnable selon la règle et selon le modèle ; None si quartier inconnu."""
    comparison = peers.compare(house["price"], house["sqft_living"], house["zipcode"])
    if comparison is None:
        return None
    median = comparison.peer_median * house["sqft_living"]
    # Le modèle est interrogé du prix médian jusqu'à +50 %, par pas de 1 %. On s'arrête au premier
    # prix jugé trop cher : au-delà, la classe peut redescendre par erreur (expérience E12).
    prices = median * np.arange(1.0, 1.51, 0.01)
    too_high = np.flatnonzero(predictor.predict_over_prices(house, prices) >= 2)
    if len(too_high) == 0:
        model_high = prices[-1]
    elif too_high[0] == 0:
        model_high = None
    else:
        model_high = prices[too_high[0] - 1]

    def down(value: float) -> int:
        return int(value // ROUND_TO * ROUND_TO)

    return PriceGuide(
        low=int(-(-comparison.fair_low // ROUND_TO) * ROUND_TO),
        median=int(round(median / ROUND_TO) * ROUND_TO),
        rule_high=down(comparison.fair_high),
        model_high=None if model_high is None else down(model_high),
    )


def area_for_price(peers: PeerReference, price: float, sqft_living: float,
                   zipcode: str) -> int | None:
    """Plus petite surface, dans ce quartier, pour laquelle ce prix serait raisonnable."""
    for area in range(int(np.ceil(sqft_living / 10) * 10), LARGEST_AREA + 1, 10):
        comparison = peers.compare(price, area, zipcode)
        if comparison is None:
            return None
        if comparison.ratio < THRESHOLDS[1]:
            return area
    return None


def comparable_sales(houses: pd.DataFrame, peers: PeerReference, house: dict,
                     count: int = 5) -> pd.DataFrame:
    """Ventes les plus proches : même code postal, même tranche de surface, caractéristiques voisines."""
    same_zip = houses[houses["zipcode"] == str(house["zipcode"])]
    bucket = peers.size_bucket(house["sqft_living"])
    group = same_zip[[peers.size_bucket(a) == bucket for a in same_zip["sqft_living"]]]
    # Le logement étudié peut être une vente du fichier : on ne le compare pas à lui-même
    itself = np.logical_and.reduce([group[c] == house[c] for c in SIMILARITY + ["price", "sqft_lot"]])
    group = group[~itself]
    if group.empty:
        return group
    spread = houses[SIMILARITY].std()
    target = pd.Series({c: float(house[c]) for c in SIMILARITY})
    distance = np.sqrt((((group[SIMILARITY] - target) / spread) ** 2).sum(axis=1))
    return group.assign(distance=distance).nsmallest(count, "distance")
