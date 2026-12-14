"""HousePrice AI : lance l'application du projet.

    python src/app.py

- http://127.0.0.1:5000 : le site (module M6, ``Frontend/``), servi par le serveur Flask
  (module M5, ``m5-backend/``) ;
- http://127.0.0.1:8501 : les compléments d'analyse (``complements/``).

Ce fichier assemble les modules sans les modifier. Ctrl+C arrête tout.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

import numpy as np
from flask import Flask, current_app, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
SITE, SERVER = ROOT / "Frontend", ROOT / "m5-backend"
COMPLEMENTS_PORT = 8501
sys.path.insert(0, str(SERVER))

from house_api import create_app  # noqa: E402
from house_api.validation import validate_record  # noqa: E402


def site_is_current() -> bool:
    """Vrai si le site a été construit après la dernière modification de ses sources."""
    built = SITE / "dist" / "index.html"
    sources = [*(SITE / "src").rglob("*"), *(p for p in SITE.iterdir() if p.is_file())]
    return built.exists() and built.stat().st_mtime > max(p.stat().st_mtime for p in sources)


def build_site() -> None:
    """Construit le site de M6. Les réponses viennent du serveur de M5, jamais de la simulation."""
    npm = shutil.which("npm")
    if npm is None:
        print("Node.js est introuvable : le site ne peut pas être construit. Installez Node.js 20.19 "
              "ou plus récent, puis relancez.")
        return
    print("Construction du site (moins d'une minute)…")
    subprocess.run([npm, "ci"], cwd=SITE, check=True)
    subprocess.run([npm, "run", "build"], cwd=SITE, check=True,
                   env={**os.environ, "VITE_USE_MOCK": "false"})


def export_models() -> None:
    """Écrit les cinq modèles qui accompagnent le SVM (script du module M5)."""
    print("Préparation des modèles (moins d'une minute)…")
    subprocess.run([sys.executable, str(SERVER / "scripts" / "export_models.py")], check=True)


def start_complements() -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(ROOT / "complements" / "app.py"),
         "--server.address", "127.0.0.1", "--server.port", str(COMPLEMENTS_PORT),
         "--server.headless", "true", "--browser.gatherUsageStats", "false"])


def create_project_app() -> Flask:
    """Serveur de M5, qui retient en plus le dernier logement classé sur le site.

    Les compléments peuvent ainsi l'expliquer sans nouvelle saisie.
    """
    app = create_app()

    @app.after_request
    def _remember_house(response):
        if request.path == "/predict" and response.status_code == 200:
            body = {k: v for k, v in request.get_json().items() if k != "model"}
            app.config["LAST_HOUSE"] = validate_record(body, app.config["CONTRACT"]).values
        return response

    @app.get("/last_house")
    def _last_house():
        house = current_app.config.get("LAST_HOUSE")
        if house is None:
            return jsonify({"error": "No house has been classified yet."}), 404
        return jsonify({k: None if isinstance(v, float) and np.isnan(v) else v for k, v in house.items()})

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Lance le site, le serveur et les compléments.")
    parser.add_argument("--sans-navigateur", action="store_true", help="n'ouvre pas le navigateur")
    options = parser.parse_args()
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "5000"))
    site_url = f"http://127.0.0.1:{port}"

    if not site_is_current():
        build_site()
    if not (SERVER / "models" / "manifest.json").exists():
        export_models()
    os.environ["HOUSE_API_URL"] = site_url  # lu par les compléments
    complements = start_complements()
    print(f"\nHousePrice AI : {site_url}\nCompléments    : http://127.0.0.1:{COMPLEMENTS_PORT}\n")
    if not options.sans_navigateur:
        threading.Timer(2, webbrowser.open, [site_url]).start()
    try:
        create_project_app().run(host=host, port=port)
    finally:
        complements.terminate()


if __name__ == "__main__":
    main()
