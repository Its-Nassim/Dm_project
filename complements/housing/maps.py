"""Cartes pydeck : un point par logement, ou un cercle par code postal."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pydeck as pdk

from .charts import BLUES
from .config import CLASS_COLORS, CLASS_NAMES

HOUSES, ZIPCODES = "logements", "codes-postaux"
_VIEW = pdk.ViewState(latitude=47.52, longitude=-122.14, zoom=8.9)
_TOOLTIP_STYLE = {"backgroundColor": "#ffffff", "color": "#191919", "fontSize": "13px",
                  "border": "1px solid #e7e7e7", "borderRadius": "6px"}


def _rgb(color: str) -> list[int]:
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def _thousands(values: pd.Series) -> pd.Series:
    return values.map(lambda v: f"{v:,.0f}".replace(",", "\u202f"))


def _deck(layer: pdk.Layer, html: str) -> pdk.Deck:
    return pdk.Deck(layers=[layer], initial_view_state=_VIEW, map_style=None,
                    tooltip={"html": html, "style": _TOOLTIP_STYLE})


def houses_map(located: pd.DataFrame) -> pdk.Deck:
    """Un point par logement, coloré par classe. L'indice de la ligne sert à la sélection."""
    points = pd.DataFrame({
        "row": located.index, "lat": located["lat"].round(5), "long": located["long"].round(5),
        "couleur": located["price_category"].map({c: _rgb(v) for c, v in CLASS_COLORS.items()}),
        "classe": located["price_category"].map(CLASS_NAMES),
        "prix": _thousands(located["price"]), "pi2": _thousands(located["price_per_sqft"]),
        "surface": _thousands(located["sqft_living"]), "zip": located["zipcode"]})
    layer = pdk.Layer("ScatterplotLayer", points, id=HOUSES, get_position=["long", "lat"],
                      get_fill_color="couleur", get_radius=45, radius_min_pixels=2,
                      radius_max_pixels=9, opacity=0.65, pickable=True, auto_highlight=True)
    return _deck(layer, "<b>{prix} $</b> · {classe}<br>{surface} pi² · {pi2} $/pi²<br>"
                        "Code postal {zip}")


def price_steps(summary: pd.DataFrame) -> np.ndarray:
    """Bornes des cinq teintes de bleu : autant de codes postaux dans chacune."""
    return np.quantile(summary["price_per_sqft"], np.linspace(0, 1, len(BLUES) + 1))


def zipcodes_map(summary: pd.DataFrame) -> pdk.Deck:
    """Un cercle par code postal : couleur = prix au pied carré, surface = nombre de ventes."""
    step = np.searchsorted(price_steps(summary)[1:-1], summary["price_per_sqft"], side="right")
    circles = pd.DataFrame({
        "zip": summary["zipcode"], "lat": summary["lat"], "long": summary["long"],
        "couleur": [_rgb(BLUES[i]) for i in step],
        "rayon": 75 * np.sqrt(summary["n_houses"]), "ventes": _thousands(summary["n_houses"]),
        "pi2": _thousands(summary["price_per_sqft"]), "prix": _thousands(summary["price"]),
        "part": _thousands(summary["share_high"] * 100)})
    layer = pdk.Layer("ScatterplotLayer", circles, id=ZIPCODES, get_position=["long", "lat"],
                      get_fill_color="couleur", get_radius="rayon", opacity=0.8, stroked=True,
                      get_line_color=[255, 255, 255], line_width_min_pixels=1, pickable=True,
                      auto_highlight=True)
    return _deck(layer, "<b>Code postal {zip}</b><br>{pi2} $/pi² (médiane)<br>Prix médian {prix} $"
                        "<br>{ventes} ventes, dont {part} % trop chères")
