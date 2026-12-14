"""Le service de prédiction doit rendre les mêmes réponses que le modèle de M4."""
import numpy as np
import pandas as pd
import pytest


def test_single_prediction(predictor, house):
    result = predictor.predict(house)
    assert result.class_id in (0, 1, 2, 3)
    assert sum(result.probabilities.values()) == pytest.approx(1)
    assert result.warnings == []


def test_matches_the_archived_test_predictions(predictor):
    from housing.config import M4_RESULTS, ROOT

    houses = pd.read_csv(ROOT / "m3-preprocessing/data/split/X_test.csv",
                         dtype={"zipcode": str}).head(300)
    archived = pd.read_csv(M4_RESULTS / "test_predictions.csv").head(300)
    result = predictor.predict_table(houses)
    assert result["predicted_class"].tolist() == archived["y_pred"].tolist()


@pytest.mark.parametrize("price", [0, -5, None, "abc"])
def test_invalid_price_is_rejected(predictor, house, price):
    with pytest.raises(ValueError, match="price"):
        predictor.predict({**house, "price": price})


def test_unknown_zipcode_is_flagged(predictor, house):
    assert "inconnu" in predictor.predict({**house, "zipcode": "99999"}).warnings[0]


def test_value_outside_training_range_is_flagged(predictor, house):
    warnings = predictor.predict({**house, "bedrooms": 40}).warnings
    assert any("bedrooms" in w for w in warnings)


def test_higher_price_raises_the_class_of_the_example(predictor, house):
    """Vrai pour cet exemple ; experiments/price_monotonicity.py mesure les exceptions."""
    classes = predictor.predict_over_prices(house, np.linspace(100_000, 900_000, 30))
    assert (np.diff(classes) >= 0).all()


def test_bad_rows_do_not_block_the_file(predictor, house):
    table = pd.DataFrame([house] * 3).astype({"price": object})
    table.loc[1, "price"] = "abc"
    result = predictor.predict_table(table)
    assert result["predicted_class"].isna().tolist() == [False, True, False]
    assert "price" in result.loc[1, "error"]


def test_file_with_only_bad_rows(predictor, house):
    result = predictor.predict_table(pd.DataFrame([{**house, "price": "abc"}]))
    assert result["predicted_class"].isna().all()
    assert result["warning"].tolist() == [""]


def test_unknown_zipcode_is_flagged_in_a_file(predictor, house):
    result = predictor.predict_table(pd.DataFrame([house, {**house, "zipcode": "99999"}]))
    assert result.loc[0, "warning"] == ""
    assert "inconnu" in result.loc[1, "warning"]


def test_missing_column_is_reported(predictor, house):
    with pytest.raises(ValueError, match="zipcode"):
        predictor.predict_table(pd.DataFrame([house]).drop(columns="zipcode"))
