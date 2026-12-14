"""Console (and optional file) logging so an invalid request is traceable without crashing the app."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import Settings

FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(settings: Settings) -> None:
    root = logging.getLogger("house_api")
    root.setLevel(settings.log_level.upper())
    if root.handlers:  # create_app() can be called several times (tests)
        return
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(FORMAT))
    root.addHandler(console)
    if settings.log_file:
        file_handler = RotatingFileHandler(settings.log_file, maxBytes=1_000_000, backupCount=3,
                                           encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(FORMAT))
        root.addHandler(file_handler)
    root.propagate = False
