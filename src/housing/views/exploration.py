"""Page Exploration : les six éléments du tableau de bord demandés par le cahier des charges."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts, datasets, state
from ..config import CLASS_NAMES, FEATURE_LABELS

NUMERIC = ["price", "price_per_sqft", "sqft_living", "sqft_lot", "sqft_above", "sqft_basement",
           "bedrooms", "bathrooms", "floors", "grade", "yr_built"]
CATEGORICAL = ["price_category", "grade", "condition", "view", "waterfront", "renovated", "zipcode"]
CORRELATED = ["price", "sqft_living", "sqft_above", "sqft_basement", "sqft_lot", "bedrooms",
              "bathrooms", "floors", "view", "condition", "grade", "yr_built"]
LOG_BY_DEFAULT = ("price", "price_per_sqft", "sqft_living", "sqft_lot", "sqft_above")


def _filters(data: pd.DataFrame) -> pd.DataFrame:
    """Filtres appliqués à toute la page, sauf au contrôle des données manquantes."""
    st.subheader("Filtres")
    a, b, c, d = st.columns([3, 3, 3, 2])
    zipcodes = a.multiselect("Codes postaux", sorted(data["zipcode"].unique()), placeholder="Tous")
    classes = b.multiselect("Classes de prix", list(CLASS_NAMES), format_func=CLASS_NAMES.get,
                            placeholder="Toutes")
    low, high = c.slider("Prix (milliers de $)", 0, 8000, (0, 8000), step=50)
    waterfront = d.selectbox("Bord de l'eau", ["Tous", "Oui", "Non"])
    keep = data["price"].between(low * 1000, high * 1000)
    if zipcodes:
        keep &= data["zipcode"].isin(zipcodes)
    if classes:
        keep &= data["price_category"].isin(classes)
    if waterfront != "Tous":
        keep &= data["waterfront"] == int(waterfront == "Oui")
    return data[keep]


def page() -> None:
    st.title("Explorer les données")
    everything = state.houses()
    data = _filters(everything)
    if len(data) < 2:
        st.warning("Aucun logement, ou un seul, ne correspond à ces filtres. Élargissez la sélection.")
        return

    a, b, c, d = st.columns(4)
    a.metric("Logements", state.number(len(data)))
    b.metric("Prix médian", state.dollars(data["price"].median()))
    c.metric("Prix médian au pi²", f"{data['price_per_sqft'].median():.0f} $")
    d.metric("Codes postaux", data["zipcode"].nunique())

    st.header("1. Statistiques descriptives")
    stats = data[NUMERIC].describe().T.rename(index=FEATURE_LABELS)
    stats["asymétrie"] = data[NUMERIC].skew().to_numpy()
    stats = stats.rename(columns={"count": "effectif", "mean": "moyenne", "std": "écart-type",
                                  "50%": "médiane"})
    stats["effectif"] = stats["effectif"].astype(int)
    st.dataframe(stats.style.format("{:,.2f}", thousands="\u202f", decimal=",",
                                    subset=stats.columns.drop("effectif"))
                 .format("{:,d}", thousands="\u202f", subset=["effectif"]),
                 height=35 * (len(stats) + 1) + 3)

    st.header("2. Données manquantes")
    raw = state.raw_houses()
    total = int(raw.isna().sum().sum())
    st.markdown(f"Le fichier brut contient **{total} valeur manquante** sur {state.number(len(raw))} "
                f"lignes. Le nettoyage a retiré {len(raw) - len(everything)} lignes : 177 reventes "
                "du même logement et 8 lignes aux valeurs impossibles.")
    with st.expander("Détail par colonne"):
        st.dataframe(datasets.missing_summary(raw, everything), hide_index=True)
        st.caption("Une année de rénovation égale à 0 signifie « jamais rénové », pas une valeur "
                   "manquante. Cette colonne est remplacée par l'indicateur « Rénové ».")

    st.header("3. Distributions numériques")
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    column = a.selectbox("Variable", NUMERIC, format_func=FEATURE_LABELS.get, key="hist")
    log = b.toggle("Échelle logarithmique", value=column in LOG_BY_DEFAULT, key=f"log_{column}",
                   disabled=column not in LOG_BY_DEFAULT)
    st.altair_chart(charts.histogram(data, column, log), width="stretch")
    show = state.number if data[column].median() >= 100 and column != "yr_built" else state.decimal
    st.caption(f"Médiane : {show(data[column].median())} · moyenne : {show(data[column].mean())}")

    st.header("4. Fréquences des catégories")
    column = st.selectbox("Variable", CATEGORICAL, format_func=FEATURE_LABELS.get, key="freq")
    st.altair_chart(charts.frequencies(data, column), width="stretch")
    if column == "zipcode" and data["zipcode"].nunique() > 20:
        st.caption("Les 20 codes postaux les plus fréquents.")

    st.header("5. Corrélations")
    method = st.segmented_control("Méthode", ["spearman", "pearson"], default="spearman",
                                  format_func=str.capitalize) or "spearman"
    st.altair_chart(charts.correlation(data[CORRELATED], method), width="stretch")
    st.caption("Spearman convient mieux ici : le prix est très asymétrique et les notes sont "
               "ordinales.")
