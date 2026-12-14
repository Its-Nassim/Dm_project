"""Chaque logement nettoyé doit retrouver ses coordonnées, sans être déplacé."""
import pytest

from housing import datasets, geo, maps


@pytest.fixture(scope="module")
def located(houses):
    return geo.add_coordinates(houses, datasets.load_raw())


def test_every_house_is_located_in_king_county(houses, located):
    assert len(located) == len(houses)
    assert (located["price"].to_numpy() == houses["price"].to_numpy()).all()
    assert located["lat"].between(47.1, 47.8).all()
    assert located["long"].between(-122.6, -121.3).all()


def test_missing_coordinates_are_refused(houses):
    raw = datasets.load_raw()
    with pytest.raises(ValueError, match="coordonnées"):
        geo.add_coordinates(houses, raw.iloc[:100])


def test_zipcode_summary_matches_the_houses(located):
    summary = geo.zipcode_summary(located).set_index("zipcode")
    assert len(summary) == 70
    assert summary["n_houses"].sum() == len(located)
    one = located[located["zipcode"] == "98115"]
    assert summary.loc["98115", "price_per_sqft"] == one["price_per_sqft"].median()
    assert summary.loc["98115", "share_high"] == pytest.approx((one["price_category"] >= 2).mean())


def test_map_points_keep_the_row_of_the_house(located):
    shown = located[located["price_category"] == 3]
    points = maps.houses_map(shown).layers[0].data
    assert len(points) == len(shown)
    first = points[0] if isinstance(points, list) else points.iloc[0]
    assert located.loc[first["row"], "price_category"] == 3
