"""Données de la carte : coordonnées des logements et résumé par code postal."""
from __future__ import annotations

import pandas as pd

# Colonnes communes aux données brutes et nettoyées, qui identifient une vente
KEY = ["price", "bedrooms", "bathrooms", "sqft_living", "sqft_lot", "floors", "waterfront", "view",
       "condition", "grade", "sqft_above", "sqft_basement", "yr_built", "zipcode"]


def add_coordinates(houses: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    """Retrouve la latitude et la longitude, absentes des données nettoyées par M1."""
    coordinates = raw.drop_duplicates(KEY)[KEY + ["lat", "long"]]
    located = houses.merge(coordinates, on=KEY, how="left", validate="many_to_one")
    if located["lat"].isna().any():
        raise ValueError("Certains logements n'ont pas de coordonnées dans les données brutes")
    return located


def zipcode_summary(located: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par code postal : centre, effectif, prix au pied carré médian, part de prix élevés."""
    return (located.assign(high=located["price_category"] >= 2)
            .groupby("zipcode")
            .agg(lat=("lat", "median"), long=("long", "median"), n_houses=("price", "size"),
                 price_per_sqft=("price_per_sqft", "median"), price=("price", "median"),
                 share_high=("high", "mean"))
            .reset_index())
