"""Les valeurs de Shapley doivent être exactes et suivre le bon sens."""
import pandas as pd
import pytest

from housing.explain import GROUPS, explain, typical_house
from housing.predictor import FEATURE_ORDER


@pytest.fixture(scope="module")
def typical(houses):
    return typical_house(houses)


def test_groups_cover_every_feature_once():
    grouped = [c for columns in GROUPS.values() for c in columns]
    assert sorted(grouped) == sorted(FEATURE_ORDER)


def test_contributions_sum_to_the_gap(predictor, house, typical):
    result = explain(predictor, house, typical)
    assert sum(result.contributions.values()) == pytest.approx(result.score - result.base)
    assert 0 <= result.base <= 3 and 0 <= result.score <= 3


def test_typical_house_explains_nothing(predictor, typical):
    result = explain(predictor, typical, typical)
    assert all(abs(v) < 1e-9 for v in result.contributions.values())
    assert predictor.classify(pd.DataFrame([typical])).tolist() == [1]


def test_only_the_changed_group_gets_an_effect(predictor, typical):
    result = explain(predictor, {**typical, "price": 900_000}, typical)
    assert result.contributions["Prix demandé"] == pytest.approx(result.score - result.base)
    assert result.strongest(+1) == ["Prix demandé"]
    assert result.strongest(-1) == []


def test_larger_area_makes_a_price_more_acceptable(predictor, typical):
    larger = {**typical, "price": 900_000, "sqft_living": 3500, "sqft_above": 3500}
    result = explain(predictor, larger, typical)
    assert result.contributions["Surface habitable"] < 0 < result.contributions["Prix demandé"]
