"""Objets chargés une seule fois, puis partagés entre les pages."""
from __future__ import annotations

import streamlit as st

from . import datasets
from .peers import PeerReference
from .predictor import Predictor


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


def dollars(value: float) -> str:
    """270000 -> '270 000 $' (espaces insécables)."""
    return f"{value:,.0f}".replace(",", "\u202f") + "\u00a0$"


def number(value: float) -> str:
    return f"{value:,.0f}".replace(",", "\u202f")


def decimal(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")
