"""Validation of incoming houses (one JSON object or one CSV row).

Rules (from the project brief and ``feature_schema.json``):
  * ``price`` is required and strictly positive;
  * ``zipcode`` is required and is a 5-digit code (it is an identifier, not a number);
  * every numeric feature must be a non-negative number; integer features must be whole numbers and
    binary features must be 0 or 1;
  * a blank numeric value other than the price is accepted and imputed by the pipeline (median),
    with a warning;
  * values outside the range seen in training, or an unknown zip code, are accepted with a warning.

All problems of a house are collected, so the client can show every error at once.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .contract import Contract

ZIPCODE_RE = re.compile(r"^\d{5}$")


class ValidationError(ValueError):
    """The input cannot be used. ``fields`` maps a column name to what is wrong with it."""

    def __init__(self, fields: dict[str, str], message: str | None = None):
        self.fields = fields
        self.message = message or "; ".join(f"{k}: {v}" for k, v in fields.items())
        super().__init__(self.message)


@dataclass
class ValidatedHouse:
    """A house that passed validation, in the exact column order of the model."""

    values: dict
    warnings: list[str] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def _to_number(value) -> float:
    """Convert a JSON/CSV value to a finite float, or raise ValueError."""
    if isinstance(value, bool):
        raise ValueError("must be a number, not a boolean")
    try:
        number = float(str(value).strip().replace(",", ".")) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        raise ValueError(f"must be a number (got {value!r})") from None
    if not math.isfinite(number):
        raise ValueError("must be a finite number")
    return number


def _normalise_zipcode(value) -> str:
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


def with_aliases(record: dict) -> dict:
    """Accept the web form payload: ``renovated`` is derived from ``yr_renovated`` when absent.

    M1 defines ``renovated = (yr_renovated != 0)``; the website sends the year the owner typed.
    """
    out = dict(record)
    if _is_blank(out.get("renovated")) and "yr_renovated" in out:
        year = out["yr_renovated"]
        if _is_blank(year):
            out["renovated"] = 0
        else:
            try:
                out["renovated"] = int(_to_number(year) != 0)
            except ValueError:
                pass  # reported below as a problem of yr_renovated
    return out


def validate_record(record: dict, contract: Contract, *, require_keys: bool = True) -> ValidatedHouse:
    """Validate one house. Raises :class:`ValidationError` listing every problem found."""
    if not isinstance(record, dict):
        raise ValidationError({}, "The house must be a JSON object of feature values.")
    record = with_aliases(record)
    problems: dict[str, str] = {}
    warnings: list[str] = []

    if require_keys:
        for name in contract.feature_order:
            if name not in record:
                problems[name] = "missing (required)"

    values: dict = {}
    for name in contract.feature_order:
        if name in problems:
            continue
        raw = record.get(name)
        if name == "zipcode":
            if _is_blank(raw):
                problems[name] = "required"
            elif not ZIPCODE_RE.match(_normalise_zipcode(raw)):
                problems[name] = f"must be a 5-digit zip code (got {raw!r})"
            else:
                values[name] = _normalise_zipcode(raw)
            continue

        if _is_blank(raw):
            if name == "price":
                problems[name] = "required and must be greater than 0"
            else:
                values[name] = np.nan
                warnings.append(f"{name} is empty: replaced by the training median.")
            continue
        try:
            number = _to_number(raw)
        except ValueError as exc:
            problems[name] = str(exc)
            continue
        if name == "price" and number <= 0:
            problems[name] = "must be greater than 0"
        elif number < 0:
            problems[name] = "must not be negative"
        elif name in contract.binary_features and number not in (0.0, 1.0):
            problems[name] = "must be 0 or 1"
        elif name in contract.integer_features and not number.is_integer():
            problems[name] = "must be a whole number"
        else:
            values[name] = number

    if "yr_renovated" in record and not _is_blank(record["yr_renovated"]):
        try:
            _to_number(record["yr_renovated"])
        except ValueError as exc:
            problems["yr_renovated"] = str(exc)

    if problems:
        raise ValidationError(problems)

    zipcode = values["zipcode"]
    if zipcode not in contract.known_zipcodes:
        warnings.append(f"Zip code {zipcode} was not seen during training: the prediction is less reliable.")
    for name, spec in contract.numerical.items():
        value = values[name]
        if not np.isnan(value) and not spec["min"] <= value <= spec["max"]:
            warnings.append(f"{name} = {value:g} is outside the trained range ({spec['min']:g} to {spec['max']:g}).")

    ignored = sorted(k for k in record if k not in contract.feature_order and k != "yr_renovated")
    return ValidatedHouse(values=values, warnings=warnings, ignored=ignored)


def to_frame(houses: list[ValidatedHouse], contract: Contract) -> pd.DataFrame:
    """Stack validated houses into the DataFrame the pipelines expect (training column order)."""
    frame = pd.DataFrame([h.values for h in houses], columns=list(contract.feature_order))
    frame["zipcode"] = frame["zipcode"].astype(str)
    return frame
