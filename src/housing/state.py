"""Objets chargés une seule fois, puis partagés entre les pages."""
from __future__ import annotations

import streamlit as st

from . import datasets, explain, geo, negotiation
from .peers import PeerReference
from .predictor import Predictor

# Pages de la navigation, remplies par app.py ; permet de passer d'une page à l'autre
PAGES: dict = {}
PENDING_HOUSE = "pending_house"


@st.cache_resource(show_spinner="Chargement du modèle…")
def predictor() -> Predictor:
    return Predictor.load()


@st.cache_resource
def peers() -> PeerReference:
    return PeerReference.load()


@st.cache_data(show_spinner="Lecture des données…")
def houses():
    return datasets.load_houses()


@st.cache_data
def raw_houses():
    return datasets.load_raw()


@st.cache_data
def examples():
    return datasets.load_examples()


@st.cache_data
def test_houses():
    return datasets.load_test_houses()


@st.cache_data(show_spinner="Placement des logements sur la carte…")
def located():
    return geo.add_coordinates(houses(), raw_houses())


@st.cache_data
def zipcodes():
    return geo.zipcode_summary(located())


@st.cache_data
def typical_house() -> dict:
    return explain.typical_house(houses())


@st.cache_data(show_spinner=False)
def explanation(house: dict) -> explain.Explanation:
    return explain.explain(predictor(), house, typical_house())


@st.cache_data(show_spinner=False)
def price_guide(house: dict) -> negotiation.PriceGuide | None:
    return negotiation.price_guide(predictor(), peers(), house)


def open_in_prediction(house) -> None:
    """Ouvre la page Prédiction avec ce logement déjà saisi."""
    st.session_state[PENDING_HOUSE] = dict(house)
    if "prediction" in PAGES:
        st.switch_page(PAGES["prediction"])


def dollars(value: float) -> str:
    """270000 -> '270 000 $' (espaces insécables)."""
    return f"{value:,.0f}".replace(",", "\u202f") + "\u00a0$"


def number(value: float) -> str:
    return f"{value:,.0f}".replace(",", "\u202f")


def decimal(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")
