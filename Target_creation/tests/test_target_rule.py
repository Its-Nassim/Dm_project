import sys
from pathlib import Path

import pandas as pd

MODULE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE / "src"))
from target_rule import classify_ratio, compute_target  # noqa: E402

LABELED = MODULE / "data" / "labeled"


def test_seuils():
    ratios = [0.849, 0.85, 1.149, 1.15, 1.399, 1.40]
    assert classify_ratio(ratios).tolist() == [0, 1, 1, 2, 2, 3]


def test_groupe_trop_petit():
    # Une seule zone, 3 tranches de 10 logements : repli sur la zone
    df = pd.DataFrame({"zipcode": ["98001"] * 30,
                       "sqft_living": range(1000, 1030),
                       "price": [200_000] * 30})
    assert set(compute_target(df)["peer_level"]) == {"coarse"}


def test_meme_resultat_que_les_fichiers_livres():
    df = pd.read_csv(LABELED / "house_labeled.csv", dtype={"zipcode": str})
    helpers = pd.read_csv(LABELED / "target_helpers.csv")
    result = compute_target(df)
    assert (result["price_category"].to_numpy() == df["price_category"].to_numpy()).all()
    assert (result["peer_median"].to_numpy() - helpers["peer_median"].to_numpy()).__abs__().max() < 1e-6
