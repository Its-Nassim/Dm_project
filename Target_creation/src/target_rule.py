"""Règle de création de la cible price_category (M2), importable."""
import numpy as np
import pandas as pd

THRESHOLDS = (0.85, 1.15, 1.40)
N_SIZE_BUCKETS = 3
MIN_GROUP_SIZE = 30


def classify_ratio(ratio):
    """Classe 0 à 3. Un ratio égal à un seuil passe dans la classe supérieure."""
    return np.digitize(ratio, THRESHOLDS)


def compute_target(df, reference=None, min_group_size=MIN_GROUP_SIZE):
    """Retourne size_bucket, peer_median, peer_level, ratio et price_category.

    reference : logements servant à calculer les médianes (par défaut df entier).
    Les tranches de surface sont toujours définies sur df.
    """
    work = pd.DataFrame({
        "zipcode": df["zipcode"].astype(str),
        "size_bucket": pd.qcut(df["sqft_living"], q=N_SIZE_BUCKETS, labels=False, duplicates="drop"),
        "price_per_sqft": df["price"] / df["sqft_living"],
    }, index=df.index)
    ref = work if reference is None else work.loc[reference.index]

    keys = ["zipcode", "size_bucket"]
    fine = ref.groupby(keys)["price_per_sqft"]
    zone = ref.groupby("zipcode")["price_per_sqft"]
    index = pd.MultiIndex.from_frame(work[keys])
    n_fine = fine.size().reindex(index, fill_value=0).to_numpy()
    n_zone = work["zipcode"].map(zone.size()).fillna(0).to_numpy()
    ok_fine, ok_zone = n_fine >= min_group_size, n_zone >= min_group_size

    work["peer_median"] = np.where(
        ok_fine, fine.median().reindex(index).to_numpy(),
        np.where(ok_zone, work["zipcode"].map(zone.median()), ref["price_per_sqft"].median()))
    work["peer_level"] = np.select([ok_fine, ok_zone], ["fine", "coarse"], default="global")
    work["ratio"] = work["price_per_sqft"] / work["peer_median"]
    work["price_category"] = classify_ratio(work["ratio"])
    return work.drop(columns="zipcode")
