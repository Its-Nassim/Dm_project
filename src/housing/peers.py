"""Explication d'un prix par comparaison aux logements semblables.

Reproduit la règle du module M2 : le prix au pied carré est divisé par la médiane des
logements du même code postal et de la même tranche de surface.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import PEER_REFERENCE_CSV, THRESHOLDS


@dataclass(frozen=True)
class PeerComparison:
    """Position d'un logement par rapport à ses pairs."""

    price_per_sqft: float
    peer_median: float
    n_houses: int
    level: str
    ratio: float
    rule_class: int
    fair_low: float
    fair_high: float

    @property
    def gap_percent(self) -> float:
        """Écart au prix médian des pairs, en pourcentage."""
        return (self.ratio - 1) * 100


class PeerReference:
    """Table des médianes par groupe de pairs."""

    def __init__(self, table: pd.DataFrame):
        self._table = table.set_index(["zipcode", "size_bucket"]).sort_index()
        # Borne supérieure de chaque tranche de surface, sauf la dernière
        self._edges = (table.groupby("size_bucket")["sqft_max"].first()
                       .sort_index().to_numpy()[:-1])

    @classmethod
    def load(cls, path: Path = PEER_REFERENCE_CSV) -> "PeerReference":
        return cls(pd.read_csv(path, dtype={"zipcode": str}))

    @property
    def zipcodes(self) -> list[str]:
        return sorted(self._table.index.get_level_values("zipcode").unique())

    def size_bucket(self, sqft_living: float) -> int:
        return int(np.searchsorted(self._edges, sqft_living, side="left"))

    def compare(self, price: float, sqft_living: float, zipcode: str) -> PeerComparison | None:
        """Compare un logement à ses pairs ; None si le code postal est inconnu."""
        key = (str(zipcode), self.size_bucket(sqft_living))
        if sqft_living <= 0 or key not in self._table.index:
            return None
        row = self._table.loc[key]
        price_per_sqft = price / sqft_living
        ratio = price_per_sqft / row["peer_median"]
        reference_price = row["peer_median"] * sqft_living
        return PeerComparison(
            price_per_sqft=price_per_sqft,
            peer_median=float(row["peer_median"]),
            n_houses=int(row["n_houses"]),
            level=str(row["peer_level"]),
            ratio=float(ratio),
            rule_class=int(np.searchsorted(THRESHOLDS, ratio, side="right")),
            fair_low=float(THRESHOLDS[0] * reference_price),
            fair_high=float(THRESHOLDS[1] * reference_price),
        )
