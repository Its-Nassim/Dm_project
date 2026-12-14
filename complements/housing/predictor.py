"""Accès au modèle par le serveur de l'équipe.

Le chargement du modèle et le contrôle d'un logement sont ceux du serveur Flask (module M5,
``house_api``). Les tableaux calculés ici passent par ``prepare_input`` (module M3). Les compléments
donnent donc toujours la même réponse que le site.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field

import matplotlib
import numpy as np
import pandas as pd

from .config import M3_SRC, M5_DIR

matplotlib.use("Agg")  # m3_tools importe pyplot ; aucune fenêtre n'est nécessaire
for folder in (M3_SRC, M5_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from house_api.config import Settings  # noqa: E402
from house_api.contract import Contract  # noqa: E402
from house_api.registry import ModelRegistry  # noqa: E402
from house_api.validation import to_frame, validate_record  # noqa: E402
from m3_tools import FEATURE_ORDER, prepare_input  # noqa: E402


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
    """Modèle par défaut du serveur et son contrat d'entrée."""

    def __init__(self, registry: ModelRegistry, contract: Contract):
        self._registry = registry
        self.contract = contract

    @classmethod
    def load(cls) -> "Predictor":
        settings = Settings()
        contract = Contract.load(settings.schema_path)
        return cls(ModelRegistry(settings, contract.class_ids), contract)

    def input_warnings(self, house: dict) -> list[str]:
        """Signale, en français, ce qui sort du domaine vu pendant l'apprentissage."""
        messages = []
        if house["zipcode"] not in self.contract.known_zipcodes:
            messages.append(f"Code postal {house['zipcode']} inconnu du modèle : "
                            "la classe et sa probabilité ne sont pas fiables.")
        for name, bounds in self.contract.numerical.items():
            value = house[name]
            if np.isnan(value):
                messages.append(f"{name} absent : remplacé par la médiane.")
            elif not bounds["min"] <= value <= bounds["max"]:
                messages.append(f"{name} = {value:g} est hors de la plage apprise "
                                f"({bounds['min']:g} à {bounds['max']:g}).")
        return messages

    def predict(self, house: dict) -> Prediction:
        """Prédit la classe d'un logement ; lève ValueError si l'entrée est invalide."""
        valid = validate_record(house, self.contract)
        classes, proba = self._registry.predict(to_frame([valid], self.contract))
        return Prediction(
            class_id=int(classes[0]),
            probabilities=dict(zip(self.contract.class_ids, proba[0].tolist())),
            warnings=self.input_warnings(valid.values),
        )

    def classify(self, houses: pd.DataFrame) -> np.ndarray:
        """Classe prédite de chaque logement."""
        return self._registry.predict(prepare_input(houses))[0]

    def predict_over_prices(self, house: dict, prices: np.ndarray) -> np.ndarray:
        """Classe prédite du même logement pour plusieurs prix demandés."""
        return self.classify(pd.DataFrame([house] * len(prices)).assign(price=prices))

    def price_level(self, houses: pd.DataFrame) -> np.ndarray:
        """Niveau de prix moyen, de 0 (moins cher) à 3 (beaucoup trop cher).

        C'est la moyenne des numéros de classe, pondérée par leurs probabilités.
        """
        return self._registry.predict(prepare_input(houses))[1] @ self.contract.class_ids
