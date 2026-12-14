"""CSV upload: valid, invalid, empty and large files, and the downloadable result."""
import io
import time

import pandas as pd
import pytest
from house_api import create_app
from house_api.config import Settings
from m5_helpers import csv_bytes


def upload(client, content, name="houses.csv", url="/predict_batch", **form):
    data = {"file": (io.BytesIO(content), name), **form}
    return client.post(url, data=data, content_type="multipart/form-data")


@pytest.fixture()
def houses(split):
    _, _, X_test, _ = split
    return X_test.head(20).reset_index(drop=True)


def test_valid_csv_is_classified_and_downloadable(client, houses):
    table = houses.assign(listing_id=[f"H{i}" for i in range(len(houses))])
    response = upload(client, csv_bytes(table))
    body = response.get_json()
    assert response.status_code == 200
    assert body["summary"]["rows"] == body["summary"]["predicted"] == 20 and body["summary"]["failed"] == 0
    assert sum(body["summary"]["class_counts"].values()) == 20
    assert body["ignored_columns"] == ["listing_id"] and body["model"] == "svm"
    first = body["rows"][0]
    assert first["row"] == 1 and first["price"] == houses.price[0] and first["class_name"]

    download = client.get(body["download_url"])
    assert download.status_code == 200 and "attachment" in download.headers["Content-Disposition"]
    result = pd.read_csv(io.BytesIO(download.data), dtype=str)
    assert len(result) == 20 and result["listing_id"][0] == "H0"  # the user's own columns are kept
    assert {"predicted_class", "predicted_label", "proba_0", "proba_3", "warnings", "error"} <= set(result)
    assert list(result["predicted_class"].astype(int)) == [r["class_id"] for r in body["rows"]]


def test_batch_matches_single_predictions(client, houses):
    body = upload(client, csv_bytes(houses.head(5)), url="/predict_batch?model=decision_tree").get_json()
    for index, row in enumerate(body["rows"]):
        single = client.post("/predict?model=decision_tree", json=houses.iloc[index].to_dict()).get_json()
        assert row["class_id"] == single["class_id"]


def test_semicolon_separated_csv_and_model_choice(client, houses):
    response = upload(client, csv_bytes(houses.head(4), sep=";"), model="knn")
    assert response.get_json()["model"] == "knn" and response.get_json()["summary"]["predicted"] == 4


def test_yr_renovated_column_replaces_renovated(client, houses):
    table = houses.head(3).drop(columns="renovated").assign(yr_renovated=[0, 2001, 0])
    body = upload(client, csv_bytes(table)).get_json()
    assert body["summary"]["predicted"] == 3 and "yr_renovated" in body["ignored_columns"]


def test_invalid_rows_are_reported_without_blocking_the_others(client, houses):
    table = houses.head(6).astype(object)
    table.loc[1, "price"] = 0
    table.loc[3, "bedrooms"] = "abc"
    table.loc[4, "zipcode"] = "12"
    body = upload(client, csv_bytes(table)).get_json()
    assert body["summary"] == {**body["summary"], "rows": 6, "predicted": 3, "failed": 3}
    errors = {r["row"]: r["error"] for r in body["rows"] if "error" in r}
    assert set(errors) == {2, 4, 5} and "price" in errors[2] and "bedrooms" in errors[4]
    result = pd.read_csv(io.BytesIO(client.get(body["download_url"]).data), dtype=str, keep_default_na=False)
    assert result["error"].ne("").sum() == 3 and result["predicted_class"].eq("").sum() == 3


def test_blank_cells_are_imputed_with_a_warning(client, houses):
    table = houses.head(2).astype(object)
    table.loc[0, "sqft_lot"] = ""
    row = upload(client, csv_bytes(table)).get_json()["rows"][0]
    assert "class_id" in row and any("sqft_lot" in w for w in row["warnings"])


def test_missing_columns_return_400(client, houses):
    response = upload(client, csv_bytes(houses.drop(columns=["price", "zipcode"])))
    body = response.get_json()
    assert response.status_code == 400 and "price" in body["error"] and "zipcode" in body["fields"]
    assert "price" in body["expected_columns"]


@pytest.mark.parametrize("content, fragment", [
    (b"", "empty"), (b"   \n \n", "empty"), (b"price,zipcode\n", "no data rows"),
    (b"\xff\xfe\x00bad", "UTF-8")])
def test_empty_or_unreadable_files_return_400(client, content, fragment):
    response = upload(client, content)
    assert response.status_code == 400 and fragment in response.get_json()["error"]


def test_request_without_a_file_returns_400(client):
    assert client.post("/predict_batch").status_code == 400
    assert client.post("/predict_batch", data={"other": "x"}, content_type="multipart/form-data").status_code == 400
    assert upload(client, b"price\n1", name="").status_code == 400


def test_unknown_and_unavailable_models(client, houses):
    assert upload(client, csv_bytes(houses), url="/predict_batch?model=gpt").status_code == 400
    assert upload(client, csv_bytes(houses), url="/predict_batch?model=random_forest").status_code == 503


def test_large_csv_is_classified_quickly(client, split):
    _, _, X_test, _ = split
    big = X_test.sample(5000, replace=True, random_state=0)
    started = time.perf_counter()
    response = upload(client, csv_bytes(big), url="/predict_batch?model=decision_tree")
    assert response.status_code == 200 and response.get_json()["summary"]["predicted"] == 5000
    assert time.perf_counter() - started < 30


def test_too_many_rows_return_400(settings, split):
    _, _, X_test, _ = split
    small = create_app(Settings(**{**settings.__dict__, "max_rows": 50}))
    response = upload(small.test_client(), csv_bytes(X_test.head(60)))
    assert response.status_code == 400 and response.get_json()["max_rows"] == 50


def test_oversized_upload_returns_413(settings, houses):
    small = create_app(Settings(**{**settings.__dict__, "max_upload_bytes": 1000}))
    response = upload(small.test_client(), csv_bytes(houses))
    assert response.status_code == 413 and "too large" in response.get_json()["error"]


@pytest.mark.parametrize("name", ["../etc/passwd", "results_zz.csv", "results_0123456789ab.txt", "x.csv"])
def test_download_rejects_unsafe_names(client, name):
    assert client.get(f"/download/{name}").status_code == 404


def test_download_of_an_unknown_result_is_404(client):
    body = client.get("/download/results_0123456789ab.csv").get_json()
    assert "expired" in body["error"]


def test_expired_results_are_purged(settings, client, houses):
    old = upload(client, csv_bytes(houses.head(2))).get_json()["download_url"]
    path = settings.results_dir / old.rsplit("/", 1)[1]
    stale = time.time() - settings.result_ttl_seconds - 60
    import os
    os.utime(path, (stale, stale))
    upload(client, csv_bytes(houses.head(2)))
    assert client.get(old).status_code == 404
