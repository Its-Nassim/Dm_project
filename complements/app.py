"""Compléments d'analyse du projet HousePrice AI.

L'application du projet est le site, lancé avec ces compléments par ``python src/app.py``.
Pour ouvrir les compléments seuls :

    streamlit run complements/app.py
"""
import streamlit as st

from housing import site, state
from housing.views import about, analysis, exploration, game, geography, models

st.set_page_config(page_title="Compléments · HousePrice AI", page_icon="➕", layout="wide")

state.PAGES["analysis"] = st.Page(
    analysis.page, title="Analyse", icon=":material/troubleshoot:", default=True)

navigation = st.navigation([
    state.PAGES["analysis"],
    st.Page(geography.page, title="Carte", icon=":material/map:", url_path="carte"),
    st.Page(exploration.page, title="Exploration", icon=":material/bar_chart:",
            url_path="exploration"),
    st.Page(models.page, title="Modèles", icon=":material/model_training:", url_path="modeles"),
    st.Page(game.page, title="Jeu", icon=":material/sports_esports:", url_path="jeu"),
    st.Page(about.page, title="À propos", icon=":material/info:", url_path="a-propos"),
], position="top")
st.caption(f"Compléments d'analyse. [Revenir au site HousePrice AI]({site.SITE_URL})")
navigation.run()
