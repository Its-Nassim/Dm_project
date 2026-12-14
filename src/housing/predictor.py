"""Service de prédiction : charge le modèle exporté par M4 et contrôle les entrées.

Le contrôle des entrées est celui du module M3 (``prepare_input``) : l'application ne
refait aucune transformation.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd

from .config import M3_SRC, MODEL_PATH, SCHEMA_JSON

matplotlib.use("Agg")  # m3_tools importe pyplot ; aucune fenêtre n'est nécessaire
if str(M3_SRC) not in sys.path:
    sys.path.insert(0, str(M3_SRC))

from m3_tools import FEATURE_ORDER, NUMERICAL, prepare_input  # noqa: E402

MAX_ROWS = 5000


@dataclass(frozen=True)
class Prediction:
    """Résultat pour un logement."""

    class_id: int
    probabilities: dict[int, float]
    warnings: list[str] = field(default_factory=list)

    @property
    def most_likely(self) -> int:
        """Classe de plus forte probabilité (peut différer de la classe prédite)."""
        return max(self.probabilities, key=self.probabilities.get)


class Predictor:
    """Modèle final et son contrat d'entrée."""

    def __init__(self, model, schema: dict):
        self._model = model
        self.schema = schema
        self.known_zipcodes = set(schema["categorical"]["zipcode"])

    @classmethod
    def load(cls, model_path: Path = MODEL_PATH, schema_path: Path = SCHEMA_JSON) -> "Predictor":
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        return cls(joblib.load(model_path), schema)

    def input_warnings(self, house: dict) -> list[str]:
        """Signale ce qui sort du domaine vu pendant l'apprentissage."""
        messages = []
        if str(house["zipcode"]) not in self.known_zipcodes:
            messages.append(f"Code postal {house['zipcode']} inconnu du modèle : "
                            "la classe et sa probabilité ne sont pas fiables.")
        for name in NUMERICAL:
            value, bounds = house.get(name), self.schema["numerical"][name]
            if value is None or pd.isna(value):
                messages.append(f"{name} absent : remplacé par la médiane.")
            elif not bounds["min"] <= float(value) <= bounds["max"]:
                messages.append(f"{name} = {float(value):g} est hors de la plage apprise "
                                f"({bounds['min']:g} à {bounds['max']:g}).")
        return messages

    def predict(self, house: dict) -> Prediction:
        """Prédit la classe d'un logement ; lève ValueError si l'entrée est invalide."""
        frame = prepare_input(pd.DataFrame([house]))
        proba = self._model.predict_proba(frame)[0]
        return Prediction(
            class_id=int(self._model.predict(frame)[0]),
            probabilities={int(c): float(p) for c, p in zip(self._model.classes_, proba)},
            warnings=self.input_warnings(frame.iloc[0].to_dict()),
        )

    def predict_over_prices(self, house: dict, prices: np.ndarray) -> np.ndarray:
        """Classe prédite du même logement pour plusieurs prix demandés."""
        frame = pd.DataFrame([house] * len(prices)).assign(price=prices)
        return self._model.predict(prepare_input(frame)).astype(int)

    def price_level(self, houses: pd.DataFrame) -> np.ndarray:
        """Niveau de prix moyen, de 0 (moins cher) à 3 (beaucoup trop cher).

        C'est la moyenne des numéros de classe, pondérée par leurs probabilités.
        """
        return self._model.predict_proba(prepare_input(houses)) @ self._model.classes_

    def predict_table(self, table: pd.DataFrame) -> pd.DataFrame:
        """Prédit un fichier entier. Une ligne invalide est signalée, sans bloquer les autres."""
        missing = [c for c in FEATURE_ORDER if c not in table.columns]
        if missing:
            raise ValueError("Colonnes manquantes : " + ", ".join(missing))
        if len(table) > MAX_ROWS:
            raise ValueError(f"Fichier limité à {MAX_ROWS} lignes")

        valid, errors = [], {}
        for position in range(len(table)):
            try:
                valid.append(prepare_input(table.iloc[[position]]).assign(_row=position))
            except ValueError as exc:
                errors[position] = str(exc)

        result = table[FEATURE_ORDER].reset_index(drop=True).copy()
        result["predicted_class"] = pd.array([pd.NA] * len(result), dtype="Int64")
        result["error"] = pd.Series([errors.get(i, "") for i in range(len(result))], dtype="object")
        result["warning"] = ""
        if valid:
            frame = pd.concat(valid, ignore_index=True)
            rows = frame.pop("_row").to_numpy()
            result.loc[rows, "warning"] = [" ".join(self.input_warnings(h))
                                           for h in frame.to_dict("records")]
            result.loc[rows, "predicted_class"] = self._model.predict(frame).astype(int)
            proba = self._model.predict_proba(frame)
            for j, class_id in enumerate(self._model.classes_):
                result[f"proba_{class_id}"] = np.nan
                result.loc[rows, f"proba_{class_id}"] = proba[:, j].round(4)
        return result
