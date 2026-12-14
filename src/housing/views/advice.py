"""Sections « Pourquoi cet avis ? » et « Négocier », sous le résultat d'une prédiction."""
from __future__ import annotations

import streamlit as st

from .. import charts, negotiation, state
from ..config import CLASS_NAMES, SQFT_TO_M2

BUYER, SELLER = "J'achète", "Je vends"


def _reason(group: str, house: dict) -> str:
    """Nom du groupe, avec la valeur du logement et celle du logement typique."""
    typical = state.typical_house()
    if group == "Prix demandé":
        detail = f"{state.dollars(house['price'])} contre {state.dollars(typical['price'])}"
    elif group == "Surface habitable":
        detail = (f"{state.number(house['sqft_living'])} pi² contre "
                  f"{state.number(typical['sqft_living'])} pi²")
    elif group == "Quartier":
        medians = state.zipcodes().set_index("zipcode")["price_per_sqft"]
        detail = (f"médiane de {medians[house['zipcode']]:.0f} $/pi² contre "
                  f"{medians[typical['zipcode']]:.0f} $/pi²")
    else:
        return f"- {group}"
    return f"- {group} : {detail}".replace("$", "\\$")


def _reasons(title: str, groups: list[str], house: dict) -> None:
    if groups:
        st.markdown(f"**{title}**\n" + "\n".join(_reason(g, house) for g in groups))


def _why(house: dict) -> None:
    st.header("Pourquoi cet avis ?")
    result = state.explanation(house)
    st.markdown(f"Sur une échelle de 0 (moins cher) à 3 (beaucoup trop cher), un logement typique du "
                f"comté est à **{state.decimal(result.base, 1)}**. Celui-ci est à "
                f"**{state.decimal(result.score, 1)}**. Voici ce qui explique l'écart.")
    st.altair_chart(charts.contributions(result.contributions), width="stretch")
    _reasons("Pousse vers « trop cher »", result.strongest(+1), house)
    _reasons("Pousse vers « moins cher »", result.strongest(-1), house)
    st.caption("À chaque fois, le logement étudié est comparé au logement typique du comté.")
    with st.expander("Comment c'est calculé"):
        st.markdown(
            "On part d'un logement typique et on remplace ses caractéristiques par celles de ce "
            "logement, groupe par groupe, dans tous les ordres possibles. L'effet d'un groupe est la "
            "moyenne des changements observés. Ce sont les **valeurs de Shapley** ; leur somme est "
            "exactement égale à l'écart entre les deux logements.\n\n"
            "Elles expliquent le raisonnement du modèle, pas les causes réelles du prix.")


def _buyer(price: int, guide: negotiation.PriceGuide) -> None:
    if price > guide.high:
        cut = price - guide.high
        st.markdown(f"Pour rester dans un prix raisonnable, ne dépassez pas "
                    f"**{state.dollars(guide.high)}**. Il faut donc obtenir une baisse d'environ "
                    f"**{state.dollars(cut)}** ({cut / price * 100:.0f}\u00a0%).")
    elif price >= guide.low:
        st.markdown("Le prix demandé est déjà raisonnable. Le prix médian des logements semblables "
                    "peut servir de point de départ à la discussion.")
    else:
        st.markdown("Le prix est plus bas que celui des logements semblables. Cherchez pourquoi avant "
                    "d'acheter : travaux, terrain, vente urgente…")


def _seller(price: int, guide: negotiation.PriceGuide) -> None:
    if price > guide.high:
        st.markdown(f"À ce prix, le logement sera jugé trop cher. La limite est de "
                    f"**{state.dollars(guide.high)}**.")
    else:
        room = guide.high - price
        st.markdown(f"Vous pouvez demander jusqu'à **{state.dollars(guide.high)}** sans sortir de "
                    f"« Prix raisonnable », soit **{state.dollars(room)}** de plus.")


def _negotiate(house: dict) -> None:
    st.header("Négocier")
    guide = state.price_guide(house)
    if guide is None:
        st.info("Pas de repère de prix pour ce code postal.")
        return
    role = st.segmented_control("Vous êtes dans quel cas ?", [BUYER, SELLER], default=BUYER,
                                required=True, key="role")
    # Un tableau plutôt que trois « metric » : les prix restent lisibles sur un petit écran
    st.markdown(f"""
| Repère pour ce logement | Prix |
|---|---:|
| Prix bas | {state.dollars(guide.low)} |
| Prix médian des logements semblables | {state.dollars(guide.median)} |
| **Limite raisonnable** | **{state.dollars(guide.high)}** |
""".replace("$", "\\$"))
    (_seller if role == SELLER else _buyer)(house["price"], guide)

    if guide.model_high is None:
        st.caption("Le modèle juge déjà trop cher le prix médian du quartier. La limite vient donc de "
                   "la seule règle de comparaison.")
    else:
        st.caption(f"Limite selon la règle de comparaison : {state.dollars(guide.rule_high)}. Selon le "
                   f"modèle : {state.dollars(guide.model_high)}. On garde la plus basse.")
    if role == BUYER and house["price"] > guide.high:
        area = negotiation.area_for_price(state.peers(), house["price"], house["sqft_living"],
                                          house["zipcode"])
        if area is not None:
            st.markdown(f"**Autre argument :** dans ce quartier, ce prix correspond à un logement d'au "
                        f"moins {state.number(area)} pi² ({state.number(area * SQFT_TO_M2)} m²). "
                        f"Celui-ci en fait {state.number(house['sqft_living'])}.")


def _comparables(house: dict) -> None:
    st.subheader("Ventes comparables")
    sales = negotiation.comparable_sales(state.houses(), state.peers(), house)
    if sales.empty:
        st.info("Aucune vente comparable dans ce code postal.")
        return
    st.markdown("Les vraies ventes les plus proches : même code postal, taille voisine et "
                "caractéristiques semblables.")
    table = sales.assign(classe=sales["price_category"].map(CLASS_NAMES))
    st.dataframe(table[["price", "sqft_living", "price_per_sqft", "bedrooms", "bathrooms", "grade",
                        "yr_built", "classe"]].rename(columns={
        "price": "Prix ($)", "sqft_living": "Surface (pi²)", "price_per_sqft": "$/pi²",
        "bedrooms": "Chambres", "bathrooms": "Salles de bain", "grade": "Note",
        "yr_built": "Année", "classe": "Classe"})
        .style.format({"Prix ($)": state.number, "Surface (pi²)": state.number, "$/pi²": "{:.0f}",
                       "Salles de bain": lambda v: f"{v:g}".replace(".", ",")}), hide_index=True)
    st.caption("Ventes de mai 2014 à mai 2015 : ce sont des repères, pas les prix d'aujourd'hui.")


def section(house: dict) -> None:
    left, right = st.columns(2, gap="large")
    with left:
        _why(house)
    with right:
        _negotiate(house)
    _comparables(house)
