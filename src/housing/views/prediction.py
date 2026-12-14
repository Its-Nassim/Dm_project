"""Page Prédiction : un logement saisi à la main, ou un fichier CSV."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from .. import charts, state
from . import advice
from ..config import CLASS_NAMES, SQFT_TO_M2

ICONS = {0: "↓", 1: "✓", 2: "↑", 3: "⇈"}


FORM_FIELDS = ["price", "bedrooms", "bathrooms", "sqft_living", "sqft_lot", "floors", "waterfront",
               "view", "condition", "grade", "sqft_basement", "yr_built", "zipcode", "renovated"]


def _fill(house) -> None:
    """Recopie un logement dans les champs du formulaire."""
    for name in FORM_FIELDS:
        value = house[name]
        st.session_state[f"in_{name}"] = value if name == "zipcode" else (
            bool(value) if name in ("waterfront", "renovated") else
            float(value) if name in ("bathrooms", "floors") else int(value))


def _apply_example() -> None:
    if st.session_state["example"] is not None:
        _fill(state.examples().iloc[st.session_state["example"]])


def _form() -> dict:
    """Champs du logement. Chaque changement relance aussitôt la prédiction."""
    pending = st.session_state.pop(state.PENDING_HOUSE, None)
    if pending is not None:  # logement choisi sur la carte ou dans le jeu
        st.session_state["example"] = None
        _fill(pending)
    elif "in_price" not in st.session_state:
        st.session_state["example"] = 4  # le modèle et la règle sont d'accord
        _apply_example()
    examples = state.examples()
    st.selectbox(
        "Partir d'un exemple", range(len(examples)), key="example", on_change=_apply_example,
        placeholder="Choisir un exemple",
        format_func=lambda i: (f"{state.dollars(examples.price[i])} · "
                               f"{state.number(examples.sqft_living[i])} pi² · {examples.zipcode[i]}"))

    st.subheader("Prix et emplacement")
    a, b = st.columns(2)
    price = a.number_input("Prix demandé ($)", 1, 20_000_000, step=5000, key="in_price")
    zipcode = b.selectbox("Code postal", state.peers().zipcodes, key="in_zipcode")

    st.subheader("Surfaces, en pieds carrés")
    a, b, c = st.columns(3)
    living = a.number_input("Habitable", 100, 20_000, step=10, key="in_sqft_living")
    basement = b.number_input("dont sous-sol", 0, 20_000, step=10, key="in_sqft_basement")
    lot = c.number_input("Terrain", 100, 2_000_000, step=100, key="in_sqft_lot")
    st.caption(f"{state.number(living * SQFT_TO_M2)} m² habitables")

    st.subheader("Logement")
    a, b, c = st.columns(3)
    bedrooms = a.number_input("Chambres", 0, 15, key="in_bedrooms")
    bathrooms = b.number_input("Salles de bain", 0.0, 10.0, step=0.25, key="in_bathrooms")
    floors = c.number_input("Étages", 1.0, 4.0, step=0.5, key="in_floors")
    a, b, c = st.columns(3)
    built = a.number_input("Année de construction", 1900, 2015, key="in_yr_built")
    waterfront = b.toggle("Bord de l'eau", key="in_waterfront")
    renovated = c.toggle("Déjà rénové", key="in_renovated")
    a, b, c = st.columns(3)
    grade = a.slider("Note de construction", 1, 13, key="in_grade")
    condition = b.slider("État général", 1, 5, key="in_condition")
    view = c.slider("Vue", 0, 4, key="in_view")

    if basement > living:
        st.error("Le sous-sol ne peut pas être plus grand que la surface habitable.")
        st.stop()
    return {"price": price, "bedrooms": bedrooms, "bathrooms": bathrooms, "sqft_living": living,
            "sqft_lot": lot, "floors": floors, "waterfront": int(waterfront), "view": view,
            "condition": condition, "grade": grade, "sqft_above": living - basement,
            "sqft_basement": basement, "yr_built": built, "zipcode": zipcode,
            "renovated": int(renovated)}


def _result(house: dict) -> None:
    predictor = state.predictor()
    prediction = predictor.predict(house)
    st.caption("Avis du modèle (SVM)")
    st.markdown(f"## {ICONS[prediction.class_id]} {CLASS_NAMES[prediction.class_id]}")
    for message in prediction.warnings:
        st.warning(message)
    st.altair_chart(charts.probabilities(prediction.probabilities), width="stretch")
    if prediction.most_likely != prediction.class_id:
        st.info("Logement proche d'un seuil : la classe prédite et la classe la plus probable "
                "diffèrent. Les probabilités viennent d'un calcul séparé du modèle.")

    comparison = state.peers().compare(house["price"], house["sqft_living"], house["zipcode"])
    if comparison:
        st.subheader("Comparé aux logements semblables")
        direction = "plus cher" if comparison.gap_percent >= 0 else "moins cher"
        st.markdown(f"Ce logement est **{abs(comparison.gap_percent):.0f} % {direction}** au pied "
                    "carré que les logements du même code postal et de taille proche.")
        a, b, c = st.columns(3)
        a.metric("Ce logement", f"{comparison.price_per_sqft:.0f} $/pi²")
        b.metric("Prix médian", f"{comparison.peer_median:.0f} $/pi²")
        c.metric("Logements comparés", comparison.n_houses)
        st.markdown(f"Prix raisonnable selon cette règle : de **{state.dollars(comparison.fair_low)}** "
                    f"à **{state.dollars(comparison.fair_high)}**.")
        if comparison.level != "fine":
            st.caption("Moins de 30 logements de cette taille : la médiane est celle de tout le "
                       "code postal.")
        if comparison.rule_class != prediction.class_id:
            st.info(f"La règle de comparaison donne « {CLASS_NAMES[comparison.rule_class]} ». "
                    "Le modèle l'a apprise à partir d'exemples et se trompe dans environ 15 % "
                    "des cas, surtout près des seuils.")

    st.subheader("Et si le prix changeait ?")
    prices = np.linspace(0.4 * house["price"], 2.2 * house["price"], 121)
    classes = predictor.predict_over_prices(house, prices)
    st.altair_chart(charts.price_bands(prices, classes, house["price"]), width="stretch")
    st.caption("Classe prédite du même logement selon le prix. Le trait noir est le prix saisi.")
    if (np.diff(classes) < 0).any():
        st.caption("Ici, la classe redescend à un moment alors que le prix monte. C'est une erreur du "
                   "modèle : la règle de comparaison, elle, ne redescend jamais.")


def _batch() -> None:
    st.markdown("Le fichier doit contenir les 15 colonnes du modèle. Une ligne invalide est "
                "signalée sans bloquer les autres.")
    sample = state.examples().drop(columns="price_category")
    st.download_button("Télécharger un fichier d'exemple", sample.to_csv(index=False),
                       "exemple_logements.csv", "text/csv")
    upload = st.file_uploader("Fichier CSV", type="csv")
    if upload is None:
        return
    try:
        table = pd.read_csv(upload, dtype={"zipcode": str})
        result = state.predictor().predict_table(table)
    except (ValueError, UnicodeDecodeError) as exc:
        st.error(f"Fichier refusé. {exc}")
        return
    done = result["predicted_class"].notna()
    a, b, c = st.columns(3)
    a.metric("Lignes lues", len(result))
    b.metric("Prédites", int(done.sum()))
    c.metric("Refusées", int((~done).sum()))
    remarks = (result["error"].fillna("") + " " + result["warning"].fillna("")).str.strip()
    result.insert(0, "Classe de prix", result["predicted_class"].map(CLASS_NAMES).fillna("Refusée"))
    result.insert(1, "Remarque", remarks)
    st.dataframe(result, hide_index=True)
    st.download_button("Télécharger les résultats", result.to_csv(index=False),
                       "resultats.csv", "text/csv")


def page() -> None:
    st.title("Ce prix est-il raisonnable ?")
    st.markdown("Décrivez un logement du comté de King : le modèle juge le prix demandé par rapport "
                "aux ventes de 2014 et 2015.")
    single, batch = st.tabs(["Un logement", "Un fichier CSV"])
    with single:
        left, right = st.columns([6, 5], gap="large")
        with left:
            house = _form()
        with right:
            _result(house)
        st.divider()
        advice.section(house)
    with batch:
        _batch()
