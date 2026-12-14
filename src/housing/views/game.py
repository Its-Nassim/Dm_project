"""Page Jeu : le joueur, le SVM et Zero-R devinent la classe des mêmes logements."""
from __future__ import annotations

import random

import streamlit as st

from .. import quiz, state
from ..config import CLASS_NAMES


def _start() -> None:
    st.session_state["quiz_houses"] = quiz.draw(state.test_houses(), random.randrange(10 ** 9))
    st.session_state["quiz_answers"] = []
    st.session_state["quiz_revealed"] = False


def _answer(class_id: int) -> None:
    st.session_state["quiz_answers"].append(class_id)
    st.session_state["quiz_revealed"] = True


def _next() -> None:
    st.session_state["quiz_revealed"] = False


def _house_card(house) -> None:
    a, b, c, d = st.columns(4)
    a.metric("Prix demandé", state.dollars(house["price"]))
    b.metric("Surface habitable", f"{state.number(house['sqft_living'])} pi²")
    c.metric("Code postal", house["zipcode"])
    d.metric("Construit en", int(house["yr_built"]))
    a, b, c, d = st.columns(4)
    a.metric("Chambres", int(house["bedrooms"]))
    b.metric("Salles de bain", f"{house['bathrooms']:g}".replace(".", ","))
    c.metric("Note de construction", f"{int(house['grade'])} / 13")
    d.metric("Bord de l'eau", "Oui" if house["waterfront"] else "Non")


def _hint(house, number: int) -> None:
    """Le prix au pied carré du logement et celui de son code postal."""
    if st.toggle("Afficher un indice", key=f"hint_{number}"):
        median = state.zipcodes().set_index("zipcode").loc[house["zipcode"], "price_per_sqft"]
        st.info(f"Ce logement : {house['price'] / house['sqft_living']:.0f} $/pi². "
                f"Médiane du code postal {house['zipcode']} : {median:.0f} $/pi².")


def _reveal(house, answer: int) -> None:
    truth, model = int(house["y_true"]), int(house["y_pred"])
    (st.success if answer == truth else st.error)(
        f"{'Bien vu' if answer == truth else 'Raté'} : la bonne réponse est "
        f"« {CLASS_NAMES[truth]} ».")
    st.markdown(f"Votre réponse : **{CLASS_NAMES[answer]}**. Réponse du SVM : "
                f"**{CLASS_NAMES[model]}** {'✓' if model == truth else '✗'}")
    peers = state.peers().compare(house["price"], house["sqft_living"], house["zipcode"])
    if peers:
        side = "au-dessus" if peers.gap_percent >= 0 else "en dessous"
        st.markdown(f"Son prix au pied carré est {abs(peers.gap_percent):.0f}\u00a0% {side} de celui "
                    "des logements semblables.")


def _scoreboard(houses, answers: list[int]) -> dict[str, int]:
    points = quiz.scores(houses, answers)
    for column, (name, value) in zip(st.columns(3), points.items()):
        column.metric(name, f"{value} / {len(answers)}")
    return points


def _final(points: dict[str, int]) -> None:
    you, model = points[quiz.PLAYER], points["SVM"]
    if you > model:
        st.success("Vous avez battu le modèle !")
        st.balloons()
    elif you == model:
        st.info("Égalité avec le modèle.")
    else:
        st.info("Le modèle gagne cette partie.")
    st.markdown("Zero-R répond toujours « Prix raisonnable ». Un modèle utile doit faire mieux que lui.")
    st.button("Rejouer", type="primary", on_click=_start)


def page() -> None:
    st.title("Battez le modèle")
    st.markdown(f"Devinez la classe de prix de {quiz.ROUNDS} vrais logements. Le SVM n'a vu aucun d'eux "
                "pendant son apprentissage.")
    if "quiz_houses" not in st.session_state:
        _start()
    houses, answers = st.session_state["quiz_houses"], st.session_state["quiz_answers"]
    revealed = st.session_state["quiz_revealed"]
    if answers:
        points = _scoreboard(houses, answers)
    if len(answers) == len(houses) and not revealed:
        _final(points)
        return

    number = len(answers) - 1 if revealed else len(answers)
    house = houses.iloc[number]
    st.subheader(f"Logement {number + 1} sur {len(houses)}")
    _house_card(house)
    if revealed:
        _reveal(house, answers[number])
        last = len(answers) == len(houses)
        a, b, _ = st.columns([2, 2, 3])
        a.button("Voir le résultat" if last else "Logement suivant", type="primary", on_click=_next)
        if b.button("Voir l'analyse complète"):
            state.open_in_prediction(house)
        return
    _hint(house, number)
    st.markdown("**Votre avis ?**")
    for column, (class_id, name) in zip(st.columns(4), CLASS_NAMES.items()):
        column.button(name, key=f"answer_{class_id}", on_click=_answer, args=(class_id,),
                      width="stretch")
