"""L'explication affichée doit suivre exactement la règle du module M2."""
import pandas as pd
import pytest


def test_rule_reproduces_every_m2_class(peers, houses):
    classes = [peers.compare(p, s, z).rule_class for p, s, z in
               zip(houses["price"], houses["sqft_living"], houses["zipcode"])]
    assert classes == houses["price_category"].tolist()


def test_reference_file_matches_its_builder():
    from housing.config import PEER_REFERENCE_CSV, ROOT

    namespace = {"__file__": str(ROOT / "scripts" / "build_peer_reference.py"), "__name__": "x"}
    exec(compile((ROOT / "scripts" / "build_peer_reference.py").read_text(encoding="utf-8"),
                 "build_peer_reference.py", "exec"), namespace)
    stored = pd.read_csv(PEER_REFERENCE_CSV, dtype={"zipcode": str})
    pd.testing.assert_frame_equal(
        stored, namespace["build"]().round({"peer_median": 4}), check_dtype=False)


@pytest.mark.parametrize("ratio, expected", [(0.84, 0), (0.86, 1), (1.14, 1), (1.16, 2),
                                             (1.39, 2), (1.41, 3)])
def test_thresholds(peers, ratio, expected):
    median = peers.compare(1, 2000, "98115").peer_median
    assert peers.compare(ratio * median * 2000, 2000, "98115").rule_class == expected


def test_fair_range_is_the_reasonable_class(peers):
    c = peers.compare(500_000, 2000, "98115")
    assert peers.compare(c.fair_low * 1.001, 2000, "98115").rule_class == 1
    assert peers.compare(c.fair_high * 0.999, 2000, "98115").rule_class == 1
    assert peers.compare(c.fair_high * 1.001, 2000, "98115").rule_class == 2


def test_unknown_zipcode_has_no_comparison(peers):
    assert peers.compare(500_000, 2000, "00000") is None
