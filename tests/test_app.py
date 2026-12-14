"""Chaque page doit s'afficher sans erreur, et réagir à la saisie."""
import pytest

testing = pytest.importorskip("streamlit.testing.v1")


def _page(name):
    script = f"from housing.views import {name}\n{name}.page()\n"
    return testing.AppTest.from_string(script, default_timeout=120).run()


@pytest.mark.parametrize("name", ["prediction", "geography", "exploration", "models", "game", "about"])
def test_page_renders(name):
    app = _page(name)
    assert not app.exception
    assert app.title


def test_price_changes_the_answer():
    app = _page("prediction")
    low = app.number_input(key="in_price").set_value(150_000).run()
    assert "Moins cher" in " ".join(m.value for m in low.markdown)
    high = app.number_input(key="in_price").set_value(2_000_000).run()
    assert "Beaucoup trop cher" in " ".join(m.value for m in high.markdown)
    assert not high.exception


def test_class_going_back_down_is_explained():
    app = _page("prediction")
    app.selectbox(key="example").set_value(3).run()
    assert any("redescend" in c.value for c in app.caption)


def test_first_example_is_consistent():
    """Le premier écran montre un cas simple : modèle et règle d'accord, classe toujours croissante."""
    app = _page("prediction")
    assert not any("redescend" in c.value for c in app.caption)
    assert not any("La règle de comparaison donne" in i.value for i in app.info)


def test_models_page_compares_with_the_rule():
    app = _page("models")
    assert "fait mieux que le SVM de l'application (85,2 %)" in " ".join(m.value for m in app.markdown)
    app.selectbox[1].set_value("K-NN").run()
    assert not app.exception


def test_example_fills_the_form():
    app = _page("prediction")
    app.selectbox(key="example").set_value(0).run()
    assert app.number_input(key="in_price").value == 290_500
    assert not app.exception


def test_basement_larger_than_house_is_refused():
    app = _page("prediction")
    app.number_input(key="in_sqft_basement").set_value(9000).run()
    assert "sous-sol" in app.error[0].value


def test_filters_update_the_dashboard():
    app = _page("exploration")
    before = app.metric[0].value
    app.multiselect[0].set_value(["98115"]).run()
    assert app.metric[0].value != before
    assert app.metric[3].value == "1"
    assert not app.exception


def test_csv_file_reports_bad_and_unknown_rows():
    from housing.datasets import load_examples

    table = load_examples().drop(columns="price_category").head(3).astype({"price": object})
    table.loc[1, "price"] = "abc"
    table.loc[2, "zipcode"] = "99999"
    app = _page("prediction")
    app.file_uploader[0].upload("essai.csv", table.to_csv(index=False).encode(), "text/csv").run()
    assert not app.exception
    result = next(d.value for d in app.dataframe if "Classe de prix" in d.value)
    assert result["Classe de prix"].tolist()[1] == "Refusée"
    assert "price" in result.loc[1, "Remarque"]
    assert "inconnu" in result.loc[2, "Remarque"]


def test_expensive_house_gets_a_negotiation_advice():
    app = _page("prediction")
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
        "from housing.views import prediction\nprediction.page()\n", default_timeout=120)
    app.session_state["pending_house"] = house
    app.run()
    assert not app.exception
    assert app.number_input(key="in_price").value == house["price"]
    assert app.number_input(key="in_sqft_basement").value == house["sqft_basement"]
    assert app.selectbox(key="in_zipcode").value == house["zipcode"]
    assert app.selectbox(key="example").value is None


def test_every_house_fits_the_form(houses):
    """Un logement choisi sur la carte ne doit jamais sortir des bornes des champs."""
    limits = {"price": (1, 20_000_000), "sqft_living": (100, 20_000), "sqft_basement": (0, 20_000),
              "sqft_lot": (100, 2_000_000), "bedrooms": (0, 15), "bathrooms": (0, 10),
              "floors": (1, 4), "yr_built": (1900, 2015), "grade": (1, 13), "condition": (1, 5),
              "view": (0, 4)}
    for name, (low, high) in limits.items():
        assert houses[name].between(low, high).all(), name
    assert (houses["sqft_living"] - houses["sqft_basement"] == houses["sqft_above"]).all()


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
