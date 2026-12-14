"""src/app.py assemble le site (M6), le serveur (M5) et les compléments, sans les modifier."""
import importlib.util
import os
from pathlib import Path

import pytest

from housing import site

ROOT = Path(__file__).resolve().parents[1]
PAGE = {"Accept": "text/html"}


@pytest.fixture(scope="module")
def launcher():
    spec = importlib.util.spec_from_file_location("project_app", ROOT / "src" / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def client(launcher, tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>House Price AI</title>", encoding="utf-8")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path))
    return launcher.create_project_app().test_client()


def test_first_page_is_the_site_of_m6(client):
    assert client.get("/", headers=PAGE).text == "<title>House Price AI</title>"
    assert client.get("/prediction", headers=PAGE).text == "<title>House Price AI</title>"


def test_house_classified_on_the_site_reaches_the_complements(client, predictor, house):
    assert client.get("/last_house").status_code == 404
    answer = client.post("/predict", json={**house, "price": 640_000}).get_json()
    last = client.get("/last_house").get_json()
    assert last["price"] == 640_000 and last["zipcode"] == house["zipcode"]
    assert predictor.predict(last).class_id == answer["class_id"]


def test_refused_house_is_not_kept(client, house):
    client.post("/predict", json=house)
    assert client.post("/predict", json={**house, "price": -1}).status_code == 400
    assert client.get("/last_house").get_json()["price"] == house["price"]


def test_payload_of_the_site_is_accepted(client, house):
    """Le site envoie ``yr_renovated`` au lieu de ``renovated``, le code postal en nombre, et des zéros."""
    payload = {k: v for k, v in house.items() if k != "renovated"}
    payload |= {"yr_renovated": 0, "zipcode": int(house["zipcode"]), "lat": 0, "long": 0, "sqft_lot": 0}
    assert client.post("/predict", json=payload).status_code == 200
    last = client.get("/last_house").get_json()
    assert last["renovated"] == 0 and last["zipcode"] == house["zipcode"]


def test_blank_values_stay_blank(client, house):
    client.post("/predict", json={**house, "bedrooms": ""})
    assert client.get("/last_house").get_json()["bedrooms"] is None


def test_values_are_adapted_to_the_form(house):
    typical = {**house, "grade": 7}
    adapted, changed = site.fit_to_form({**house, "grade": None, "sqft_lot": 0, "yr_built": 2024}, typical)
    assert (adapted["grade"], adapted["sqft_lot"], adapted["yr_built"]) == (7, 100, 2015)
    assert set(changed) == {"grade", "sqft_lot", "yr_built"}
    assert site.fit_to_form(house, typical) == (house, [])


def test_server_off_gives_no_house(monkeypatch):
    monkeypatch.setattr(site, "SITE_URL", "http://127.0.0.1:9")
    assert site.last_house() is None


def test_site_is_rebuilt_when_its_sources_change(launcher, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "SITE", tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "package.json").write_text("{}", encoding="utf-8")
    assert not launcher.site_is_current()
    (tmp_path / "dist").mkdir()
    built = tmp_path / "dist" / "index.html"
    built.write_text("", encoding="utf-8")
    os.utime(built, (4e9, 4e9))
    assert launcher.site_is_current()
