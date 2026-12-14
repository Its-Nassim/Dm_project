"""HousePrice AI : point d'entrée de l'application Streamlit.

    streamlit run src/app.py
"""
import streamlit as st

from housing import state
from housing.views import about, exploration, game, geography, models, prediction

st.set_page_config(page_title="HousePrice AI", page_icon="🏠", layout="wide")

state.PAGES["prediction"] = st.Page(
    prediction.page, title="Prédiction", icon=":material/sell:", url_path="prediction", default=True)

navigation = st.navigation([
    state.PAGES["prediction"],
    st.Page(geography.page, title="Carte", icon=":material/map:", url_path="carte"),
    st.Page(exploration.page, title="Exploration", icon=":material/bar_chart:",
            url_path="exploration"),
    st.Page(models.page, title="Modèles", icon=":material/model_training:", url_path="modeles"),
    st.Page(game.page, title="Jeu", icon=":material/sports_esports:", url_path="jeu"),
    st.Page(about.page, title="À propos", icon=":material/info:", url_path="a-propos"),
], position="top")
navigation.run()
