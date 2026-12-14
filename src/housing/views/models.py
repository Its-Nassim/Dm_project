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

    st.header("Un modèle fait-il mieux que la formule ?")
    rule = datasets.load_rule_comparison()
    st.markdown("La classe se calcule aussi sans apprentissage automatique : le prix au pied carré, divisé "
                "par la médiane du quartier. Le tableau donne l'exactitude sur le test, sans puis avec ce "
                "**rapport** comme variable. Les médianes viennent des logements d'apprentissage seulement.")
    st.table((rule * 100).rename(columns={"sans rapport": "Sans le rapport",
                                          "avec rapport": "Avec le rapport"})
             .style.format("{:.1f} %", decimal=",", na_rep="–"))
    st.markdown(f"Dans un quartier connu, la formule ({_percent(rule.loc['Formule seule', 'avec rapport'])}) "
                "fait mieux que le SVM de l'application "
                f"({_percent(rule.loc['SVM (RBF)', 'sans rapport'])}). Ce SVM ne connaît pas le rapport : son "
                "score mesure à quel point il a retrouvé la règle seul. Avec le rapport, l'arbre et le SVM "
                "égalent la formule, sans la dépasser.")

    st.header("Les erreurs de chaque modèle")
    name = st.selectbox("Modèle", list(datasets.MODELS))
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Matrice de confusion")
        st.altair_chart(charts.confusion(datasets.load_confusion(name)), width="stretch")
    with right:
        st.subheader("Courbes ROC")
        st.altair_chart(charts.roc(datasets.load_roc(name)), width="stretch")

    st.header("Et dans un quartier inconnu ?")
    st.markdown("F1 macro moyen sur cinq plis, selon que les codes postaux du test ont été vus ou non "
                "pendant l'apprentissage.")
    st.dataframe(datasets.load_generalisation().style.format("{:.3f}", decimal=","))
    st.markdown("Sans médiane locale, la formule perd son avantage. La forêt aléatoire et l'arbre résistent "
                "mieux, mais leur exactitude dépasse à peine celle de Zero-R. Aucun modèle ne doit servir "
                "hors du comté de King.")
    sure = datasets.load_reliability()["exactitude_sup_90"]
    st.markdown("La probabilité affichée ne prévient pas du problème. Quand elle dépasse 90 %, le SVM a raison "
                f"dans **{_percent(sure['codes postaux connus'])}** des cas dans un quartier connu, et "
                f"dans **{_percent(sure['codes postaux inconnus'])}** seulement dans un quartier inconnu.")


def _percent(value: float) -> str:
    return f"{state.decimal(value * 100, 1)} %"
