"""Build the static data used by the Analytics page of the site (M6).

The page needs the class distribution and a few summaries of the cleaned data. Rather than
shipping a chart library or asking the Flask API for statistics it does not serve, the figures
are computed once here and written to ``Frontend/src/data/analytics.json``.

    python scripts/build_analytics.py

Only the standard library is used, so the script runs without the project's Python packages.
"""
from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_CSV = ROOT / "Data_Cleaning" / "data" / "processed" / "house_clean.csv"
LABELED_CSV = ROOT / "Target_creation" / "data" / "labeled" / "house_labeled.csv"
OUT = ROOT / "Frontend" / "src" / "data" / "analytics.json"

LABELS = {
    0: "Cheaper than average",
    1: "Reasonable price",
    2: "Over priced",
    3: "Too over priced",
}
# Readable price bins (USD): the raw maximum (7.7 M) would leave every sale in the first bin.
PRICE_BINS = [0, 200_000, 300_000, 400_000, 500_000, 650_000, 800_000,
              1_000_000, 1_500_000, 2_000_000, 3_000_000, 8_000_000]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def median(values: list[float]) -> float:
    return round(statistics.median(values), 2)


def share(count: int, total: int) -> float:
    return round(count / total, 4)


def main() -> None:
    clean = read_csv(CLEAN_CSV)
    labeled = read_csv(LABELED_CSV)
    if len(clean) != len(labeled):
        raise SystemExit(f"{CLEAN_CSV.name} and {LABELED_CSV.name} do not have the same length")
    for index, (house, label) in enumerate(zip(clean, labeled)):
        if abs(float(house["price"]) - float(label["price"])) > 1e-6:
            raise SystemExit(f"row {index + 1}: the two files are not aligned")

    prices = [float(house["price"]) for house in clean]
    per_sqft = [float(house["price_per_sqft"]) for house in clean]
    classes = [int(label["price_category"]) for label in labeled]
    total = len(clean)

    by_class: dict[int, list[dict[str, str]]] = defaultdict(list)
    for house, class_id in zip(clean, classes):
        by_class[class_id].append(house)

    class_rows = []
    for class_id in sorted(LABELS):
        houses = by_class.get(class_id, [])
        class_rows.append({
            "id": class_id,
            "label": LABELS[class_id],
            "count": len(houses),
            "share": share(len(houses), total),
            "median_price": median([float(h["price"]) for h in houses]) if houses else 0,
            "median_price_per_sqft": median([float(h["price_per_sqft"]) for h in houses])
            if houses else 0,
        })

    histogram = []
    for start, end in zip(PRICE_BINS, PRICE_BINS[1:]):
        count = sum(1 for price in prices if start <= price < end)
        histogram.append({"from": start, "to": end, "count": count})

    zipcode_counts = Counter(house["zipcode"] for house in clean)
    by_zipcode: dict[str, list[dict[str, str]]] = defaultdict(list)
    for house in clean:
        by_zipcode[house["zipcode"]].append(house)
    top_zipcodes = [
        {
            "zipcode": zipcode,
            "count": count,
            "median_price": median([float(h["price"]) for h in by_zipcode[zipcode]]),
            "median_price_per_sqft": median(
                [float(h["price_per_sqft"]) for h in by_zipcode[zipcode]]),
        }
        for zipcode, count in zipcode_counts.most_common(12)
    ]

    payload = {
        "source": {
            "clean": str(CLEAN_CSV.relative_to(ROOT)).replace("\\", "/"),
            "labels": str(LABELED_CSV.relative_to(ROOT)).replace("\\", "/"),
        },
        "rows": total,
        "zipcodes": len(zipcode_counts),
        "price": {
            "min": round(min(prices), 2),
            "median": median(prices),
            "mean": round(statistics.fmean(prices), 2),
            "max": round(max(prices), 2),
        },
        "price_per_sqft": {
            "median": median(per_sqft),
            "mean": round(statistics.fmean(per_sqft), 2),
        },
        "waterfront_share": share(sum(1 for h in clean if h["waterfront"] == "1"), total),
        "renovated_share": share(sum(1 for h in clean if h["renovated"] == "1"), total),
        "classes": class_rows,
        "price_histogram": histogram,
        "zipcode_top": top_zipcodes,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({total} rows, {len(zipcode_counts)} zip codes)")


if __name__ == "__main__":
    main()
