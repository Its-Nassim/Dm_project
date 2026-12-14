"""Lien avec le site de l'équipe : reprend le dernier logement classé (``src/app.py``)."""
from __future__ import annotations

import json
import os
from urllib.error import URLError
from urllib.request import urlopen

SITE_URL = os.environ.get("HOUSE_API_URL", "http://127.0.0.1:5000")

# Bornes des champs de la page Analyse
LIMITS = {"price": (1, 20_000_000), "sqft_living": (100, 20_000), "sqft_basement": (0, 20_000),
          "sqft_lot": (100, 2_000_000), "bedrooms": (0, 15), "bathrooms": (0, 10), "floors": (1, 4),
          "yr_built": (1900, 2015), "grade": (1, 13), "condition": (1, 5), "view": (0, 4),
          "waterfront": (0, 1), "renovated": (0, 1)}


def last_house() -> dict | None:
    """Dernier logement classé sur le site ; None s'il n'y en a pas ou si le serveur est arrêté."""
    try:
        with urlopen(f"{SITE_URL}/last_house", timeout=2) as response:
            return json.load(response)
    except (URLError, TimeoutError):
        return None


def fit_to_form(house: dict, typical: dict) -> tuple[dict, list[str]]:
    """Logement utilisable dans les champs, et noms des valeurs qu'il a fallu changer.

    Le site accepte des champs vides ou à zéro. Une valeur absente est remplacée par celle du
    logement typique, une valeur hors bornes par la borne la plus proche.
    """
    result, changed = dict(house), []
    for name, (low, high) in LIMITS.items():
        value = typical[name] if house[name] is None else house[name]
        result[name] = min(max(value, low), high)
        if result[name] != house[name]:
            changed.append(name)
    result["sqft_basement"] = min(result["sqft_basement"], result["sqft_living"])
    result["sqft_above"] = result["sqft_living"] - result["sqft_basement"]
    for name in ("sqft_basement", "sqft_above"):
        if result[name] != house[name] and name not in changed:
            changed.append(name)
    return result, changed
