"""Règles du jeu « Battez le modèle »."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CLASS_NAMES

PLAYER = "Vous"
ROUNDS = 10
ZERO_R_ANSWER = 1   # Zero-R répond toujours la classe la plus fréquente


def draw(test_set: pd.DataFrame, seed: int, rounds: int = ROUNDS) -> pd.DataFrame:
    """Tire des logements de test. Chaque classe a la même chance, pour un jeu varié."""
    rng = np.random.default_rng(seed)
    classes = rng.choice(list(CLASS_NAMES), size=rounds)
    chosen: list[int] = []
    for class_id in classes:
        candidates = test_set.index[test_set["y_true"] == class_id].difference(chosen)
        chosen.append(int(rng.choice(candidates)))
    return test_set.loc[chosen].reset_index(drop=True)


def scores(houses: pd.DataFrame, answers: list[int]) -> dict[str, int]:
    """Bonnes réponses du joueur, du SVM et de Zero-R sur les logements déjà joués."""
    played = houses.head(len(answers))
    truth = played["y_true"].to_numpy()
    return {
        PLAYER: int((truth == np.array(answers, dtype=int)).sum()),
        "SVM": int((truth == played["y_pred"].to_numpy()).sum()),
        "Zero-R": int((truth == ZERO_R_ANSWER).sum()),
    }
