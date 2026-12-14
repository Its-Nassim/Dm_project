"""Single-house endpoints, service endpoints and the error contract (HTTP 400 / 404 / 405 / 413 / 503)."""
import pytest
from house_api import create_app
from house_api.config import Settings

LABELS = {0: "Cheaper than average", 1: "Reasonable price", 2: "Over priced", 3: "Too over priced"}


def test_health(client):
    body = client.get("/health").get_json()
    assert body["status"] == "ok" and body["model_loaded"] is True
    assert body["models_available"] == 5 and body["models_total"] == 6


def test_schema_is_served_for_the_form(client, contract):
    body = client.get("/schema").get_json()
    assert body["feature_order"] == list(contract.feature_order)
    assert "98115" in body["categorical"]["zipcode"]


def test_models_listing(client):
    body = client.get("/models").get_json()
    by_key = {m["key"]: m for m in body["models"]}
    assert len(by_key) == 6 and body["default_model"] == "svm"
    assert by_key["svm"]["available"] and by_key["svm"]["metrics"]["accuracy"] > 0.85
    assert by_key["random_forest"]["available"] is False


def test_model_info_default_and_selected(client):
    default = client.get("/model_info").get_json()
    assert default["model"]["key"] == "svm" and default["model"]["best_params"]["clf__C"] == 100
    assert default["classes"]["3"] == "Too over priced"
    tree = client.get("/model_info?model=decision_tree").get_json()
    assert tree["model"]["feature_importance"]["price"] > 0


def test_model_info_errors(client):
    assert client.get("/model_info?model=nope").status_code == 400
    assert client.get("/model_info?model=random_forest").status_code == 503


def test_model_info_is_404_when_no_model_is_loaded(tmp_path):
    empty = Settings(models_dir=tmp_path, deployed_model=tmp_path / "none.joblib",
                     results_dir=tmp_path, frontend_dist=tmp_path / "nope")
    client = create_app(empty).test_client()
    assert client.get("/model_info").status_code == 404
    assert client.get("/health").get_json()["status"] == "degraded"
    assert client.post("/predict", json={}).status_code == 503


def test_predict_accepts_the_website_payload(client, house):
    response = client.post("/predict", json=house)
    body = response.get_json()
    assert response.status_code == 200
    assert body["model"] == "svm" and body["class_id"] in LABELS
    assert body["class_name"] == LABELS[body["class_id"]]
    assert set(body["probabilities"]) == {"0", "1", "2", "3"}
    assert sum(body["probabilities"].values()) == pytest.approx(1.0, abs=1e-3)
    assert "latency_ms" in body and "lat" in body["ignored_fields"]


@pytest.mark.parametrize("key", ["zero_r", "knn", "decision_tree", "naive_bayes"])
def test_predict_with_each_available_model(client, house, key):
    from_query = client.post(f"/predict?model={key}", json=house).get_json()
    from_body = client.post("/predict", json={**house, "model": key}).get_json()
    assert from_query["model"] == from_body["model"] == key
    assert from_query["class_id"] == from_body["class_id"]


def test_only_the_asking_price_changes_the_category(client, house):
    """Sanity check of the target definition: same house, different price, different class."""
    cheap = client.post("/predict", json={**house, "price": 150000}).get_json()["class_id"]
    pricey = client.post("/predict", json={**house, "price": 3000000}).get_json()["class_id"]
    assert cheap < pricey and pricey >= 2


def test_predict_all_compares_the_available_models(client, house):
    body = client.post("/predict_all", json=house).get_json()
    assert {r["model"] for r in body["results"]} == {"zero_r", "knn", "decision_tree", "naive_bayes", "svm"}
    assert body["unavailable"][0]["model"] == "random_forest"
    assert body["majority_class_id"] in LABELS and isinstance(body["all_agree"], bool)


@pytest.mark.parametrize("changes, field", [
    ({"price": 0}, "price"), ({"price": -10}, "price"), ({"price": None}, "price"),
    ({"bedrooms": "many"}, "bedrooms"), ({"zipcode": "12"}, "zipcode"), ({"waterfront": 3}, "waterfront")])
def test_invalid_values_return_400_with_the_field(client, house, changes, field):
    response = client.post("/predict", json={**house, **changes})
    assert response.status_code == 400
    assert field in response.get_json()["fields"] and response.get_json()["error"]


def test_missing_required_fields_return_400_with_expected_fields(client):
    body = client.post("/predict", json={"price": 300000}).get_json()
    assert "bedrooms" in body["fields"] and "price" in body["expected_fields"]


def test_wrong_body_types_return_400(client, house):
    assert client.post("/predict", data="price=1", content_type="text/plain").status_code == 400
    assert client.post("/predict", data="{broken", content_type="application/json").status_code == 400
    assert client.post("/predict", json=[house]).status_code == 400
    assert client.post("/predict", json="text").status_code == 400
    assert client.post("/predict", data="", content_type="application/json").status_code == 400


def test_unknown_model_is_400_and_missing_model_is_503(client, house):
    unknown = client.post("/predict?model=gpt", json=house)
    assert unknown.status_code == 400 and "svm" in unknown.get_json()["valid_models"]
    missing = client.post("/predict?model=random_forest", json=house)
    assert missing.status_code == 503 and "svm" in missing.get_json()["available_models"]


def test_unknown_route_and_method(client):
    assert client.get("/nope").status_code == 404 and "error" in client.get("/nope").get_json()
    assert client.get("/predict").status_code == 405


def test_root_describes_the_api_when_the_frontend_is_not_built(client):
    assert "endpoints" in client.get("/").get_json()


def test_root_serves_the_built_frontend(tmp_path, settings):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    app = create_app(Settings(**{**settings.__dict__, "frontend_dist": dist}))
    client = app.test_client()
    assert b"app" in client.get("/").data
    assert b"app" in client.get("/prediction", headers={"Accept": "text/html"}).data  # React route
    assert client.get("/predict/other", headers={"Accept": "text/html"}).status_code == 404  # API path
    assert client.get("/download/x", headers={"Accept": "text/html"}).status_code == 404


def test_internal_errors_do_not_crash_the_server(app, house, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("boom")

    monkeypatch.setattr(app.config["REGISTRY"], "predict", boom)
    app.config["PROPAGATE_EXCEPTIONS"] = False
    response = app.test_client().post("/predict", json=house)
    assert response.status_code == 500 and "Internal server error" in response.get_json()["error"]
    monkeypatch.undo()
    assert app.test_client().post("/predict", json=house).status_code == 200


def test_cors_allows_the_dev_server(client):
    response = client.options("/predict", headers={"Origin": "http://localhost:4173",
                                                   "Access-Control-Request-Method": "POST"})
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:4173"
