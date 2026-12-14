"""Flask backend of the house-price relevance classifier (module M5).

``create_app()`` loads the feature contract and the six trained pipelines once, then registers the
routes. Nothing is trained here: the application only serves models exported offline by M4 / M5.
"""
from __future__ import annotations

import logging
import time

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from .config import Settings
from .contract import Contract
from .errors import ApiError
from .logging_setup import setup_logging
from .registry import ModelRegistry
from .routes import api, is_api_path

logger = logging.getLogger("house_api")


def create_app(settings: Settings | None = None, registry: ModelRegistry | None = None) -> Flask:
    settings = settings or Settings()
    setup_logging(settings)

    dist = settings.frontend_dist
    app = Flask(__name__, static_folder=str(dist / "assets") if dist.exists() else None,
                static_url_path="/assets")
    app.config["MAX_CONTENT_LENGTH"] = settings.max_upload_bytes
    app.config["SETTINGS"] = settings
    app.config["CONTRACT"] = Contract.load(settings.schema_path)
    app.config["REGISTRY"] = registry or ModelRegistry(settings, app.config["CONTRACT"].class_ids)
    CORS(app, resources={r"/*": {"origins": list(settings.cors_origins)}})
    app.register_blueprint(api)
    _register_hooks(app)
    _register_error_handlers(app)
    for warning in app.config["REGISTRY"].version_warnings():
        logger.warning(warning)
    return app


def _register_hooks(app: Flask) -> None:
    @app.before_request
    def _start_timer():
        g.started = time.perf_counter()

    @app.after_request
    def _log_request(response):
        elapsed = (time.perf_counter() - g.get("started", time.perf_counter())) * 1000
        logger.info("%s %s -> %s (%.1f ms)", request.method, request.path, response.status_code, elapsed)
        return response


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def _api_error(error: ApiError):
        if error.status >= 500:
            logger.error("%s %s: %s", request.method, request.path, error.message)
        return jsonify(error.to_dict()), error.status

    @app.errorhandler(413)
    def _too_large(_error):
        limit_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify({"error": f"The file is too large (limit {limit_mb} MB)."}), 413

    @app.errorhandler(HTTPException)
    def _http_error(error: HTTPException):
        dist = app.config["SETTINGS"].frontend_dist
        wants_page = (error.code == 404 and request.method == "GET"
                      and not is_api_path(request.path)
                      and "text/html" in request.headers.get("Accept", "")
                      and (dist / "index.html").exists())
        if wants_page:  # client-side routes of the React app (/prediction, /model, ...)
            return send_from_directory(dist, "index.html")
        return jsonify({"error": error.description or error.name}), error.code

    @app.errorhandler(Exception)
    def _unexpected(error: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.path)
        return jsonify({"error": "Internal server error. The request was not processed."}), 500
