"""Page Modèles : comparaison des six familles et détail du modèle retenu."""
from __future__ import annotations

import streamlit as st

from .. import charts, datasets, state

METRICS = {"f1_macro": "F1 macro", "accuracy": "Exactitude",
           "balanced_accuracy": "Exactitude équilibrée", "roc_auc_ovr_macro": "ROC-AUC",
           "qwk": "Kappa pondéré (QWK)"}


def page() -> None:
    st.title("Comparer les modèles")
    table = datasets.load_comparison()
    best = table.loc["SVM (RBF)"]
    st.markdown("Six familles d'algorithmes, réglées par validation croisée à cinq plis, puis évaluées "
                "sur les mêmes 4 286 logements de test.")
    a, b, c = st.columns(3)
    a.metric("Modèle retenu", "SVM (RBF)")
    b.metric("Exactitude", f"{state.decimal(best['accuracy'] * 100, 1)} %")
    c.metric("F1 macro", state.decimal(best["f1_macro"], 3))

    metric = st.selectbox("Métrique", METRICS, format_func=METRICS.get)
    st.altair_chart(charts.model_scores(table, metric, METRICS[metric]), width="stretch")
    with st.expander("Toutes les métriques"):
        st.dataframe(table[list(METRICS)].astype(float).rename(columns=METRICS)
                     .style.format("{:.3f}", decimal=","))

    left, right = st.columns(2, gap="large")
    with left:
        st.header("Matrice de confusion")
        name = st.selectbox("Modèle", list(datasets.MODELS))
        st.altair_chart(charts.confusion(datasets.load_confusion(name)), width="stretch")
    with right:
        st.header("Courbes ROC du SVM")
        st.altair_chart(charts.roc(datasets.load_test_predictions()), width="stretch")

    st.header("Et dans un quartier inconnu ?")
    results = datasets.load_generalisation()
    if results is None:
        st.info("Lancez `python experiments/grouped_zipcode_cv.py` pour calculer ces résultats.")
        return
    pivot = results.pivot(index="modele", columns="protocole", values="f1_macro_mean")
    pivot = pivot.loc[["SVM", "Arbre elague", "Zero-R"]].rename(index={"Arbre elague": "Arbre élagué"})
    st.markdown("F1 macro moyen sur cinq plis, selon que les codes postaux du test ont été vus ou non "
                "pendant l'apprentissage.")
    st.dataframe(pivot.rename_axis("Modèle").rename(columns=str.capitalize)
                 .style.format("{:.3f}", decimal=","))
    st.markdown("Le SVM est le meilleur dans les quartiers connus, mais l'arbre élagué résiste mieux "
                "ailleurs. Aucun des deux ne doit servir hors du comté de King.")
