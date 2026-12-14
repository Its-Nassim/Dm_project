"""Entry point of the Flask backend.

    python m5-backend/app.py            # http://127.0.0.1:5000
    flask --app m5-backend/app run      # same, through the Flask CLI

Environment variables (all optional) are listed in ``house_api/config.py``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from house_api import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG") == "1")
