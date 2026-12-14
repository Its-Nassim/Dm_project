"""Runtime settings of the Flask backend (paths, limits, defaults).

Every value can be overridden with an environment variable so the same code runs on a laptop,
in the tests and on a server without any edit.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
M5_DIR = ROOT / "m5-backend"


def _env_path(name: str, default: Path) -> Path:
    return Path(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    """Everything the application needs to know about its environment."""

    schema_path: Path = field(default_factory=lambda: _env_path(
        "SCHEMA_PATH", ROOT / "m3-preprocessing" / "model" / "feature_schema.json"))
    models_dir: Path = field(default_factory=lambda: _env_path("MODELS_DIR", M5_DIR / "models"))
    deployed_model: Path = field(default_factory=lambda: _env_path(
        "DEPLOYED_MODEL", ROOT / "m4-decision-tree" / "model" / "house_model.joblib"))
    metadata_path: Path = field(default_factory=lambda: _env_path(
        "MODEL_METADATA", ROOT / "m4-decision-tree" / "model" / "model_metadata.json"))
    comparison_csv: Path = field(default_factory=lambda: _env_path(
        "COMPARISON_CSV", ROOT / "m4-decision-tree" / "results" / "final_comparison.csv"))
    frontend_dist: Path = field(default_factory=lambda: _env_path(
        "FRONTEND_DIST", ROOT / "Frontend" / "dist"))
    results_dir: Path = field(default_factory=lambda: _env_path(
        "RESULTS_DIR", Path(tempfile.gettempdir()) / "house_api_results"))
    default_model: str = field(default_factory=lambda: os.environ.get("DEFAULT_MODEL", "svm"))
    max_upload_bytes: int = int(os.environ.get("MAX_UPLOAD_MB", "5")) * 1024 * 1024
    max_rows: int = int(os.environ.get("MAX_ROWS", "5000"))
    result_ttl_seconds: int = int(os.environ.get("RESULT_TTL_SECONDS", "3600"))
    cors_origins: tuple[str, ...] = tuple(os.environ.get(
        "CORS_ORIGINS", "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:5173,http://127.0.0.1:5173").split(","))
    log_level: str = os.environ.get("LOG_LEVEL", "INFO")
    log_file: str = os.environ.get("LOG_FILE", "")
