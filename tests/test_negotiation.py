"""Les repères de prix doivent respecter la règle de M2 et l'avis du modèle."""
import pytest

from housing.negotiation import SIMILARITY, area_for_price, comparable_sales, price_guide


@pytest.fixture(scope="module")
def some_houses(houses):
    return [h for _, h in houses.sample(12, random_state=7).iterrows()]


def test_limits_are_ordered_and_reasonable(predictor, peers, some_houses):
    for house in some_houses:
        guide = price_guide(predictor, peers, house.to_dict())
        assert guide.low < guide.median < guide.rule_high
        assert guide.high <= guide.rule_high
        for price in (guide.low, guide.high):
            assert peers.compare(price, house["sqft_living"], house["zipcode"]).rule_class == 1


def test_model_agrees_with_its_own_limit(predictor, peers, some_houses):
    for house in some_houses:
        guide = price_guide(predictor, peers, house.to_dict())
        if guide.model_high is not None:
            assert predictor.predict({**house.to_dict(), "price": guide.model_high}).class_id <= 1


def test_asking_price_does_not_move_the_limits(predictor, peers, house):
    expected = price_guide(predictor, peers, house)
    assert price_guide(predictor, peers, {**house, "price": 3 * house["price"]}) == expected


def test_unknown_zipcode_has_no_guide(predictor, peers, house):
    assert price_guide(predictor, peers, {**house, "zipcode": "99999"}) is None


def test_area_is_the_smallest_that_works(peers, house):
    price = 1.6 * peers.compare(house["price"], house["sqft_living"], house["zipcode"]).fair_high
    area = area_for_price(peers, price, house["sqft_living"], house["zipcode"])
    assert area > house["sqft_living"]
    assert peers.compare(price, area, house["zipcode"]).rule_class <= 1
    assert peers.compare(price, area - 10, house["zipcode"]).rule_class >= 2


def test_impossible_price_has_no_area(peers, house):
    assert area_for_price(peers, 10 ** 9, house["sqft_living"], house["zipcode"]) is None


def test_comparables_share_the_peer_group_and_exclude_the_house(houses, peers, some_houses):
    for house in some_houses:
        sales = comparable_sales(houses, peers, house.to_dict())
        assert (sales["zipcode"] == house["zipcode"]).all()
        bucket = peers.size_bucket(house["sqft_living"])
        assert all(peers.size_bucket(a) == bucket for a in sales["sqft_living"])
        assert sales["distance"].is_monotonic_increasing
        same = (sales[SIMILARITY + ["price", "sqft_lot"]] == house[SIMILARITY + ["price", "sqft_lot"]])
        assert not same.all(axis=1).any()
