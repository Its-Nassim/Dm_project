"""Construit data/peer_reference.csv, la table des prix médians par groupe de pairs.

La table résume les fichiers du module M2 : une ligne par code postal et par tranche
de surface. L'application s'en sert pour expliquer une prédiction sans relire les
21 428 logements.

    python scripts/build_peer_reference.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "complements"))

from housing.config import HELPERS_CSV, LABELED_CSV, PEER_REFERENCE_CSV  # noqa: E402


def build() -> pd.DataFrame:
    houses = pd.read_csv(LABELED_CSV, dtype={"zipcode": str})
    helpers = pd.read_csv(HELPERS_CSV)
    if len(houses) != len(helpers):
        raise ValueError("house_labeled.csv et target_helpers.csv ne correspondent pas")
    houses = houses[["zipcode", "sqft_living"]].join(
        helpers[["size_bucket", "peer_median", "peer_level"]])

    table = (houses.groupby(["zipcode", "size_bucket"])
             .agg(n_houses=("sqft_living", "size"),
                  peer_median=("peer_median", "first"),
                  peer_level=("peer_level", "first"))
             .reset_index())
    # Les bornes des tranches sont communes à tous les codes postaux
    bounds = houses.groupby("size_bucket")["sqft_living"].agg(["min", "max"])
    table["sqft_min"] = table["size_bucket"].map(bounds["min"])
    table["sqft_max"] = table["size_bucket"].map(bounds["max"])
    return table[["zipcode", "size_bucket", "sqft_min", "sqft_max", "n_houses",
                  "peer_level", "peer_median"]]


if __name__ == "__main__":
    reference = build()
    PEER_REFERENCE_CSV.parent.mkdir(exist_ok=True)
    reference.round({"peer_median": 4}).to_csv(PEER_REFERENCE_CSV, index=False)
    print(f"{PEER_REFERENCE_CSV.name} : {len(reference)} groupes")
