"""CSV upload: parsing, per-row validation, one vectorised prediction, downloadable result file."""
from __future__ import annotations

import csv
import io
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import Settings
from .contract import Contract
from .errors import ApiError
from .registry import ModelRegistry
from .validation import ValidationError, to_frame, validate_record, with_aliases

RESULT_NAME_RE = re.compile(r"^results_[0-9a-f]{12}\.csv$")


@dataclass
class BatchResult:
    rows: list[dict]
    summary: dict
    ignored_columns: list[str]
    table: pd.DataFrame  # original upload + prediction columns, written to the download file


def read_upload(raw: bytes, settings: Settings) -> pd.DataFrame:
    """Decode an uploaded CSV (comma or semicolon separated) into a table of strings."""
    if not raw or not raw.strip():
        raise ApiError("The uploaded file is empty.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ApiError("The file must be UTF-8 encoded text (a CSV file).") from None
    try:
        table = pd.read_csv(io.StringIO(text), sep=None, engine="python", dtype=str,
                            keep_default_na=False, skip_blank_lines=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, csv.Error) as exc:
        raise ApiError(f"Could not read the CSV file: {exc}") from None
    table.columns = [str(c).strip() for c in table.columns]
    if table.empty:
        raise ApiError("The CSV file has a header but no data rows.")
    if len(table) > settings.max_rows:
        raise ApiError(f"The CSV file has {len(table)} rows; the limit is {settings.max_rows}.",
                       status=400, max_rows=settings.max_rows)
    return table


def check_columns(table: pd.DataFrame, contract: Contract) -> list[str]:
    """Raise if a required column is absent; return the unexpected columns that will be ignored."""
    have = set(table.columns)
    required = [c for c in contract.feature_order
                if not (c == "renovated" and "yr_renovated" in have)]
    missing = [c for c in required if c not in have]
    if missing:
        raise ApiError("Missing required columns: " + ", ".join(missing), status=400,
                       fields={c: "missing column" for c in missing},
                       expected_columns=list(contract.feature_order),
                       found_columns=list(table.columns))
    return [c for c in table.columns if c not in contract.feature_order]


def classify_table(table: pd.DataFrame, contract: Contract, registry: ModelRegistry,
                   model_key: str | None) -> BatchResult:
    """Predict every valid row at once; an invalid row is reported without blocking the others."""
    ignored = check_columns(table, contract)
    houses, positions, errors = [], [], {}
    for position, record in enumerate(table.to_dict("records")):
        try:
            houses.append(validate_record(with_aliases(record), contract, require_keys=False))
            positions.append(position)
        except ValidationError as exc:
            errors[position] = exc.message

    class_ids: dict[int, int] = {}
    probabilities: dict[int, list[float]] = {}
    if houses:
        predicted, proba = registry.predict(to_frame(houses, contract), model_key)
        for index, position in enumerate(positions):
            class_ids[position] = int(predicted[index])
            probabilities[position] = [round(float(p), 4) for p in proba[index]]

    house_at = dict(zip(positions, houses))
    rows, counts = [], {contract.labels[c]: 0 for c in contract.class_ids}
    for position in range(len(table)):
        record = table.iloc[position]
        price = _as_float(record.get("price"))
        if position in errors:
            rows.append({"row": position + 1, "price": price, "error": errors[position]})
            continue
        class_id = class_ids[position]
        house = house_at[position]
        counts[contract.labels[class_id]] += 1
        item = {
            "row": position + 1,
            "price": price,
            "class_id": class_id,
            "class_name": contract.labels[class_id],
            "probabilities": {str(c): p for c, p in zip(contract.class_ids, probabilities[position])},
        }
        if house.warnings:
            item["warnings"] = house.warnings
        rows.append(item)

    summary = {"rows": len(rows), "predicted": len(rows) - len(errors), "failed": len(errors),
               "class_counts": counts}
    return BatchResult(rows=rows, summary=summary, ignored_columns=ignored,
                       table=_result_table(table, rows, contract))


def _as_float(value) -> float | None:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _result_table(table: pd.DataFrame, rows: list[dict], contract: Contract) -> pd.DataFrame:
    out = table.copy()
    out["predicted_class"] = [r.get("class_id", "") for r in rows]
    out["predicted_label"] = [r.get("class_name", "") for r in rows]
    for class_id in contract.class_ids:
        out[f"proba_{class_id}"] = [r["probabilities"][str(class_id)] if "probabilities" in r else ""
                                    for r in rows]
    out["warnings"] = [" ".join(r.get("warnings", [])) for r in rows]
    out["error"] = [r.get("error", "") for r in rows]
    return out


# ---------------------------------------------------------------- result files
def save_result(table: pd.DataFrame, settings: Settings) -> str:
    """Write the result CSV (after removing expired files) and return its public file name."""
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    purge_expired(settings)
    name = f"results_{uuid.uuid4().hex[:12]}.csv"
    table.to_csv(settings.results_dir / name, index=False, encoding="utf-8")
    return name


def purge_expired(settings: Settings) -> int:
    cutoff = time.time() - settings.result_ttl_seconds
    removed = 0
    for path in Path(settings.results_dir).glob("results_*.csv"):
        if path.stat().st_mtime < cutoff:
            path.unlink(missing_ok=True)
            removed += 1
    return removed
