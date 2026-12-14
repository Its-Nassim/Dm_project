"""Chemins, libellés et couleurs partagés par l'application."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Artefacts produits par les modules M1 à M4 (lus, jamais modifiés)
RAW_CSV = ROOT / "Data_Cleaning" / "data" / "raw" / "usa_house_data.csv"
CLEAN_CSV = ROOT / "Data_Cleaning" / "data" / "processed" / "house_clean.csv"
LABELED_CSV = ROOT / "Target_creation" / "data" / "labeled" / "house_labeled.csv"
HELPERS_CSV = ROOT / "Target_creation" / "data" / "labeled" / "target_helpers.csv"
EXAMPLES_CSV = ROOT / "Target_creation" / "data" / "labeled" / "example_houses.csv"
M3_SRC = ROOT / "m3-preprocessing" / "src"
TEST_CSV = ROOT / "m3-preprocessing" / "data" / "split" / "X_test.csv"
SCHEMA_JSON = ROOT / "m3-preprocessing" / "model" / "feature_schema.json"
MODEL_PATH = ROOT / "m4-decision-tree" / "model" / "house_model.joblib"
METADATA_JSON = ROOT / "m4-decision-tree" / "model" / "model_metadata.json"
M4_RESULTS = ROOT / "m4-decision-tree" / "results"

# Artefacts ajoutés par l'application et les expériences complémentaires
PEER_REFERENCE_CSV = ROOT / "data" / "peer_reference.csv"
EXTRA_RESULTS = ROOT / "experiments" / "results"

# Seuils de la cible (module M2) : rapport entre le prix au pied carré et la
# médiane des logements comparables
THRESHOLDS = (0.85, 1.15, 1.40)

CLASS_NAMES = {
    0: "Moins cher que la moyenne",
    1: "Prix raisonnable",
    2: "Trop cher",
    3: "Beaucoup trop cher",
}
# Palette vérifiée pour le daltonisme ; le nom de la classe est toujours affiché
CLASS_COLORS = {0: "#257de0", 1: "#00b894", 2: "#f2a600", 3: "#ec4647"}

SERIES_BLUE = "#257de0"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"

SQFT_TO_M2 = 0.09290304

FEATURE_LABELS = {
    "price": "Prix demandé ($)",
    "price_per_sqft": "Prix au pied carré ($)",
    "bedrooms": "Chambres",
    "bathrooms": "Salles de bain",
    "sqft_living": "Surface habitable (pi²)",
    "sqft_lot": "Surface du terrain (pi²)",
    "floors": "Étages",
    "waterfront": "Bord de l'eau",
    "view": "Note de la vue",
    "condition": "État général",
    "grade": "Note de construction",
    "sqft_above": "Surface hors sol (pi²)",
    "sqft_basement": "Surface du sous-sol (pi²)",
    "yr_built": "Année de construction",
    "zipcode": "Code postal",
    "renovated": "Rénové",
    "price_category": "Classe de prix",
}
