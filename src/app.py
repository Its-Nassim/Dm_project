"""HousePrice AI : point d'entrée de l'application Streamlit.

    streamlit run src/app.py
"""
import streamlit as st

from housing.views import about, exploration, models, prediction

st.set_page_config(page_title="HousePrice AI", page_icon="🏠", layout="wide")

navigation = st.navigation([
    st.Page(prediction.page, title="Prédiction", icon=":material/sell:", url_path="prediction",
            default=True),
    st.Page(exploration.page, title="Exploration", icon=":material/bar_chart:",
            url_path="exploration"),
    st.Page(models.page, title="Modèles", icon=":material/model_training:", url_path="modeles"),
    st.Page(about.page, title="À propos", icon=":material/info:", url_path="a-propos"),
], position="top")
navigation.run()
