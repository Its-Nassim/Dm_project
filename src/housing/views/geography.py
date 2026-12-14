"""Page Carte : où sont les logements chers, et où sont les logements trop chers ?"""
from __future__ import annotations

import streamlit as st

from .. import maps, state
from ..charts import BLUES
from ..config import CLASS_COLORS, CLASS_NAMES

BY_HOUSE, BY_ZIPCODE = "Logements", "Codes postaux"


def _legend(entries: list[tuple[str, str]]) -> None:
    """Légende : pastille de couleur et nom, sur une ligne."""
    st.html(" ".join(
        f'<span style="display:inline-flex;align-items:center;margin-right:18px;font-size:14px">'
        f'<span style="width:12px;height:12px;border-radius:50%;background:{color};'
        f'margin-right:6px"></span>{name}</span>' for color, name in entries))


def _by_house(located) -> None:
    a, b = st.columns(2, gap="large")
    classes = a.multiselect("Classes affichées", list(CLASS_NAMES), default=list(CLASS_NAMES),
                            format_func=CLASS_NAMES.get, key="map_classes")
    top = int(located["price"].max())
    budget = b.select_slider("Budget maximum ($)",
                             [200_000, 300_000, 400_000, 500_000, 750_000, 1_000_000, 2_000_000, top],
                             value=top, format_func=state.dollars, key="map_budget")
    shown = located[located["price_category"].isin(classes) & (located["price"] <= budget)]
    st.caption(f"{state.number(len(shown))} logements affichés. Cliquez sur un point pour l'analyser.")
    _legend([(CLASS_COLORS[c], CLASS_NAMES[c]) for c in CLASS_NAMES])
    if shown.empty:
        st.info("Aucun logement ne correspond à ces filtres.")
        return
    event = st.pydeck_chart(maps.houses_map(shown), height=560, key="map_houses",
                            on_select="rerun", selection_mode="single-object")
    picked = event.selection["objects"].get(maps.HOUSES) if event else None
    if picked:
        _selected(located.loc[picked[0]["row"]])
    shore = located[located["waterfront"] == 1]
    st.markdown(
        f"**À remarquer :** les points rouges suivent les rives. {(shore['price_category'] == 3).mean():.0%} "
        f"des {len(shore)} logements au bord de l'eau sont « beaucoup trop chers », contre "
        f"{(located.loc[located['waterfront'] == 0, 'price_category'] == 3).mean():.0%} des autres. "
        "La règle compare la taille et le quartier, pas la proximité de l'eau : c'est une limite de "
        "notre cible.".replace("%", "\u00a0%"))


def _selected(house) -> None:
    with st.container(border=True):
        a, b, c, d = st.columns(4)
        a.metric("Prix de vente", state.dollars(house["price"]))
        b.metric("Surface", f"{state.number(house['sqft_living'])} pi²")
        c.metric("Prix au pied carré", f"{house['price_per_sqft']:.0f} $/pi²")
        d.metric("Code postal", house["zipcode"])
        st.markdown(f"Classe : **{CLASS_NAMES[house['price_category']]}**")
        if st.button("Analyser ce logement", type="primary"):
            state.open_in_prediction(house)


def _by_zipcode(located) -> None:
    summary = state.zipcodes()
    steps = maps.price_steps(summary)
    st.caption("Couleur : prix médian au pied carré. Taille du cercle : nombre de ventes.")
    _legend([(BLUES[i], f"{steps[i]:.0f} à {steps[i + 1]:.0f} $/pi²") for i in range(len(BLUES))])
    st.pydeck_chart(maps.zipcodes_map(summary), height=560, key="map_zipcodes")
    low, high = summary["price_per_sqft"].min(), summary["price_per_sqft"].max()
    st.markdown(
        f"**Cher ne veut pas dire trop cher.** Le prix au pied carré médian va de {low:.0f} à "
        f"{high:.0f} $ selon le code postal, mais chaque logement est jugé par rapport à son propre "
        f"quartier. La part de logements « trop chers » ou « beaucoup trop chers » reste entre {summary['share_high'].min():.0%} et "
        f"{summary['share_high'].max():.0%}.".replace("%", "\u00a0%"))
    with st.expander("Voir les chiffres par code postal"):
        st.dataframe(summary.drop(columns=["lat", "long"]).rename(columns={
            "zipcode": "Code postal", "n_houses": "Ventes", "price_per_sqft": "Médiane $/pi²",
            "price": "Prix médian ($)", "share_high": "Part trop chère"})
            .sort_values("Médiane $/pi²", ascending=False)
            .style.format({"Médiane $/pi²": "{:.0f}", "Prix médian ($)": state.number,
                           "Part trop chère": "{:.0%}"}), hide_index=True)


def page() -> None:
    st.title("La carte du comté de King")
    st.markdown("Les 21 428 ventes de 2014 et 2015, à leur emplacement réel.")
    mode = st.segmented_control("Afficher", [BY_HOUSE, BY_ZIPCODE], default=BY_HOUSE,
                                required=True, key="map_mode")
    if mode == BY_ZIPCODE:
        _by_zipcode(state.located())
    else:
        _by_house(state.located())
