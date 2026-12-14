"""Compléments : chaque page doit s'afficher sans erreur, et réagir à la saisie."""
import pytest

from housing import site

testing = pytest.importorskip("streamlit.testing.v1")


def _page(name):
    script = f"from housing.views import {name}\n{name}.page()\n"
    return testing.AppTest.from_string(script, default_timeout=120).run()


@pytest.mark.parametrize("name", ["analysis", "geography", "exploration", "models", "game", "about"])
def test_page_renders(name):
    app = _page(name)
    assert not app.exception
    assert app.title


def test_price_changes_the_answer():
    app = _page("analysis")
    low = app.number_input(key="in_price").set_value(150_000).run()
    assert "Moins cher" in " ".join(m.value for m in low.markdown)
    high = app.number_input(key="in_price").set_value(2_000_000).run()
    assert "Beaucoup trop cher" in " ".join(m.value for m in high.markdown)
    assert not high.exception


def test_class_going_back_down_is_explained():
    app = _page("analysis")
    app.selectbox(key="example").set_value(3).run()
    assert any("redescend" in c.value for c in app.caption)


def test_first_example_is_consistent():
    """Le premier écran montre un cas simple : modèle et règle d'accord, classe toujours croissante."""
    app = _page("analysis")
    assert not any("redescend" in c.value for c in app.caption)
    assert not any("La règle de comparaison donne" in i.value for i in app.info)


def test_models_page_compares_with_the_rule():
    app = _page("models")
    assert "fait mieux que le SVM du projet (85,2 %)" in " ".join(m.value for m in app.markdown)
    app.selectbox[1].set_value("K-NN").run()
    assert not app.exception


def test_example_fills_the_form():
    app = _page("analysis")
    app.selectbox(key="example").set_value(0).run()
    assert app.number_input(key="in_price").value == 290_500
    assert not app.exception


def test_basement_larger_than_house_is_refused():
    app = _page("analysis")
    app.number_input(key="in_sqft_basement").set_value(9000).run()
    assert "sous-sol" in app.error[0].value


def test_filters_update_the_dashboard():
    app = _page("exploration")
    before = app.metric[0].value
    app.multiselect[0].set_value(["98115"]).run()
    assert app.metric[0].value != before
    assert app.metric[3].value == "1"
    assert not app.exception


def test_expensive_house_gets_a_negotiation_advice():
    app = _page("analysis")
    app.number_input(key="in_price").set_value(2_000_000).run()
    text = " ".join(m.value for m in app.markdown)
    assert "obtenir une baisse" in text
    assert "Pousse vers « trop cher »" in text
    app.segmented_control(key="role").set_value("Je vends").run()
    assert "sera jugé trop cher" in " ".join(m.value for m in app.markdown)
    assert not app.exception


def test_house_from_another_page_fills_the_form(houses):
    house = houses[houses["sqft_basement"] > 0].iloc[0].to_dict()
    app = testing.AppTest.from_string(
        "from housing.views import analysis\nanalysis.page()\n", default_timeout=120)
    app.session_state["pending_house"] = house
    app.run()
    assert not app.exception
    assert app.number_input(key="in_price").value == house["price"]
    assert app.number_input(key="in_sqft_basement").value == house["sqft_basement"]
    assert app.selectbox(key="in_zipcode").value == house["zipcode"]
    assert app.selectbox(key="example").value is None


def test_every_house_fits_the_form(houses):
    """Un logement choisi sur la carte ne doit jamais sortir des bornes des champs."""
    for name, (low, high) in site.LIMITS.items():
        assert houses[name].between(low, high).all(), name
    assert (houses["sqft_living"] - houses["sqft_basement"] == houses["sqft_above"]).all()


def test_last_house_of_the_site_fills_the_form(monkeypatch, house):
    monkeypatch.setattr(site, "last_house", lambda: {**house, "price": 777_000, "bedrooms": None})
    app = _page("analysis")
    app.button[0].click().run()
    assert not app.exception
    assert app.number_input(key="in_price").value == 777_000
    assert app.selectbox(key="in_zipcode").value == house["zipcode"]
    assert "chambres" in app.info[0].value


def test_site_without_any_house_is_explained(monkeypatch):
    monkeypatch.setattr(site, "last_house", lambda: None)
    app = _page("analysis")
    app.button[0].click().run()
    assert "Classez d'abord un logement sur le site" in app.info[0].value
    assert not app.exception


def test_map_filters_and_zipcode_view():
    app = _page("geography")
    before = app.caption[0].value
    app.multiselect(key="map_classes").set_value([3]).run()
    assert app.caption[0].value != before
    app.multiselect(key="map_classes").set_value([]).run()
    assert "Aucun logement" in app.info[0].value
    app.segmented_control(key="map_mode").set_value("Codes postaux").run()
    assert "Cher ne veut pas dire trop cher" in " ".join(m.value for m in app.markdown)
    assert not app.exception


def test_full_game():
    app = _page("game")
    truth = app.session_state["quiz_houses"]["y_true"].tolist()
    for class_id in truth:
        app.button(key=f"answer_{class_id}").click().run()
        assert "Bien vu" in app.success[0].value
        app.button[0].click().run()
    assert app.metric[0].value == "10 / 10"
    assert not app.exception
    app.button[0].click().run()  # Rejouer
    assert app.session_state["quiz_answers"] == []


def test_wrong_answer_and_hint():
    app = _page("game")
    truth = int(app.session_state["quiz_houses"]["y_true"][0])
    app.toggle[0].set_value(True).run()
    assert "Médiane du code postal" in app.info[0].value
    app.button(key=f"answer_{(truth + 1) % 4}").click().run()
    assert "Raté" in app.error[0].value
