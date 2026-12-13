"""Chaque page doit s'afficher sans erreur, et réagir à la saisie."""
import pytest

testing = pytest.importorskip("streamlit.testing.v1")


def _page(name):
    script = f"from housing.views import {name}\n{name}.page()\n"
    return testing.AppTest.from_string(script, default_timeout=120).run()


@pytest.mark.parametrize("name", ["prediction", "exploration", "models", "about"])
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
    result = app.dataframe[0].value
    assert result["Classe de prix"].tolist()[1] == "Refusée"
    assert "price" in result.loc[1, "Remarque"]
    assert "inconnu" in result.loc[2, "Remarque"]
