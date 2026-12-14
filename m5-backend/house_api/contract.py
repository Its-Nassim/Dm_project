"""Input contract of the model, read from ``feature_schema.json`` (written by M3).

The schema is the single source of truth: column names and order, numeric ranges, known zip codes and
class labels are never hard-coded in the backend, so a new schema is picked up without code changes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Contract:
    """The exact set of inputs the trained pipelines expect."""

    raw: dict
    feature_order: tuple[str, ...]
    numerical: dict[str, dict]
    known_zipcodes: frozenset[str]
    labels: dict[int, str]
    units: dict[str, str]

    @classmethod
    def load(cls, path: Path) -> "Contract":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            raw=raw,
            feature_order=tuple(raw["feature_order"]),
            numerical=raw["numerical"],
            known_zipcodes=frozenset(str(z) for z in raw["categorical"]["zipcode"]),
            labels={int(k): v for k, v in raw["labels"].items()},
            units=raw.get("units", {}),
        )

    @property
    def class_ids(self) -> list[int]:
        return sorted(self.labels)

    @property
    def integer_features(self) -> set[str]:
        return {n for n, spec in self.numerical.items() if spec.get("integer")}

    @property
    def binary_features(self) -> set[str]:
        """Numeric features restricted to 0/1 (waterfront, renovated)."""
        return {n for n, spec in self.numerical.items()
                if spec.get("integer") and spec["min"] == 0 and spec["max"] == 1}
