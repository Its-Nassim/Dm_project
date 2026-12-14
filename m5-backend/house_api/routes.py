"""HTTP endpoints. The routes only translate between HTTP and the validation / registry layers."""
from __future__ import annotations

import logging
import time

import sklearn
from flask import Blueprint, current_app, jsonify, request, send_from_directory

from . import batch
from .errors import ApiError
from .registry import MODEL_SPECS, ModelUnavailable, UnknownModel
from .validation import ValidationError, to_frame, validate_record

api = Blueprint("api", __name__)
logger = logging.getLogger("house_api.routes")
STARTED = time.time()
API_SEGMENTS = frozenset({"predict", "predict_batch", "predict_all", "health", "model_info", "models",
                          "schema", "download"})


def is_api_path(path: str) -> bool:
    """True for the first path segment of an API route (``/prediction`` is a React page, not an API path)."""
    return path.strip("/").split("/", 1)[0] in API_SEGMENTS


def _ctx():
    return current_app.config["CONTRACT"], current_app.config["REGISTRY"], current_app.config["SETTINGS"]


def _model_key(body: dict | None = None) -> str | None:
    key = request.args.get("model") or request.form.get("model")
    if not key and isinstance(body, dict):
        key = body.get("model")
    return str(key).strip().lower() if key else None


def _resolve(registry, key):
    """Return the loaded model for ``key`` or raise the matching ApiError (400 unknown, 503 missing)."""
    try:
        return registry.get(key)
    except UnknownModel:
        raise ApiError(f"Unknown model '{key}'.", status=400,
                       valid_models=[s.key for s in MODEL_SPECS]) from None
    except ModelUnavailable as exc:
        raise ApiError(str(exc), status=503, available_models=registry.available_keys()) from None


def _json_body() -> dict:
    if not request.is_json:
        raise ApiError("Request must be JSON (Content-Type: application/json).", status=400)
    body = request.get_json(silent=True)
    if body is None:
        raise ApiError("The request body is not valid JSON.", status=400)
    if not isinstance(body, dict):
        raise ApiError("The request body must be one JSON object describing a single house.", status=400)
    return body


def _validated_house(body: dict):
    contract = current_app.config["CONTRACT"]
    record = {k: v for k, v in body.items() if k != "model"}
    try:
        return validate_record(record, contract)
    except ValidationError as exc:
        logger.warning("Rejected /predict input: %s", exc.message)
        raise ApiError(exc.message or "Invalid input.", status=400, fields=exc.fields,
                       expected_fields=list(contract.feature_order)) from None


def _prediction(contract, class_id: int, proba_row) -> dict:
    return {
        "class_id": int(class_id),
        "class_name": contract.labels[int(class_id)],
        "probabilities": {str(c): round(float(p), 4) for c, p in zip(contract.class_ids, proba_row)},
    }


# --------------------------------------------------------------------- service
@api.get("/")
def index():
    settings = current_app.config["SETTINGS"]
    index_file = settings.frontend_dist / "index.html"
    if index_file.exists():
        return send_from_directory(settings.frontend_dist, "index.html")
    return jsonify({
        "service": "House price relevance API",
        "message": "Frontend not built (run `npm run build` in Frontend/). The API is available.",
        "endpoints": ["GET /health", "GET /schema", "GET /models", "GET /model_info",
                      "POST /predict", "POST /predict_all", "POST /predict_batch", "GET /download/<file>"],
    })


@api.get("/health")
def health():
    _, registry, _ = _ctx()
    available = registry.available_keys()
    return jsonify({
        "status": "ok" if registry.default_key in available else "degraded",
        "model_loaded": registry.default_key in available,
        "default_model": registry.default_key,
        "models_available": len(available),
        "models_total": len(MODEL_SPECS),
        "uptime_seconds": round(time.time() - STARTED, 1),
    })


@api.get("/schema")
def schema():
    contract, _, _ = _ctx()
    return jsonify(contract.raw)


@api.get("/models")
def models():
    _, registry, _ = _ctx()
    return jsonify({"default_model": registry.default_key,
                    "models": [registry.describe(s.key) for s in MODEL_SPECS]})


@api.get("/model_info")
def model_info():
    contract, registry, _ = _ctx()
    key = _model_key()
    if key is None and registry.default_key not in registry.available_keys():
        raise ApiError("No model is loaded.", status=404)
    model = _resolve(registry, key)
    pipeline = model.pipeline
    deployed = registry.deployed_metadata if model.path == registry.settings.deployed_model else {}
    return jsonify({
        "model_loaded": True,
        "model": registry.describe(model.spec.key) | {
            "estimator": type(pipeline.named_steps["clf"]).__name__ if hasattr(pipeline, "named_steps") else None,
            "best_params": deployed.get("best_params"),
            "feature_importance": registry.feature_importance(model.spec.key),
        },
        "models": [registry.describe(s.key) for s in MODEL_SPECS],
        "classes": {str(c): contract.labels[c] for c in contract.class_ids},
        "feature_order": list(contract.feature_order),
        "units": contract.units,
        "versions": {"scikit_learn": sklearn.__version__},
        "warnings": registry.version_warnings(),
    })


# ------------------------------------------------------------------ prediction
@api.post("/predict")
def predict():
    contract, registry, _ = _ctx()
    body = _json_body()
    model = _resolve(registry, _model_key(body))
    house = _validated_house(body)

    started = time.perf_counter()
    predicted, proba = registry.predict(to_frame([house], contract), model.spec.key)
    latency = (time.perf_counter() - started) * 1000
    result = _prediction(contract, predicted[0], proba[0])
    logger.info("predict model=%s class=%s latency=%.1fms", model.spec.key, result["class_id"], latency)
    return jsonify({"model": model.spec.key, "model_name": model.spec.label, **result,
                    "warnings": house.warnings, "ignored_fields": house.ignored,
                    "latency_ms": round(latency, 1)})


@api.post("/predict_all")
def predict_all():
    """Classify one house with every available model, to compare the six families."""
    contract, registry, _ = _ctx()
    body = _json_body()
    house = _validated_house(body)
    frame = to_frame([house], contract)

    results, unavailable = [], []
    for spec in MODEL_SPECS:
        if spec.key not in registry.available_keys():
            unavailable.append({"model": spec.key, "error": registry.models[spec.key].error})
            continue
        predicted, proba = registry.predict(frame, spec.key)
        results.append({"model": spec.key, "model_name": spec.label,
                        **_prediction(contract, predicted[0], proba[0])})
    if not results:
        raise ApiError("No model is loaded.", status=503)
    votes = [r["class_id"] for r in results]
    majority = max(set(votes), key=votes.count)
    logger.info("predict_all models=%d classes=%s", len(results), votes)
    return jsonify({"results": results, "unavailable": unavailable,
                    "majority_class_id": majority, "majority_class_name": contract.labels[majority],
                    "all_agree": len(set(votes)) == 1,
                    "warnings": house.warnings, "ignored_fields": house.ignored})


@api.post("/predict_batch")
def predict_batch():
    contract, registry, settings = _ctx()
    model = _resolve(registry, _model_key())
    upload = request.files.get("file")
    if upload is None:
        raise ApiError("No file was sent. Upload a CSV under the 'file' form field.", status=400)
    if not upload.filename:
        raise ApiError("No file selected.", status=400)

    started = time.perf_counter()
    table = batch.read_upload(upload.read(), settings)
    result = batch.classify_table(table, contract, registry, model.spec.key)
    name = batch.save_result(result.table, settings)
    logger.info("predict_batch file=%s model=%s rows=%d failed=%d in %.2fs", upload.filename,
                model.spec.key, result.summary["rows"], result.summary["failed"],
                time.perf_counter() - started)
    return jsonify({"model": model.spec.key, "summary": result.summary, "rows": result.rows,
                    "ignored_columns": result.ignored_columns, "download_url": f"/download/{name}"})


@api.get("/download/<name>")
def download(name: str):
    settings = current_app.config["SETTINGS"]
    if not batch.RESULT_NAME_RE.match(name):
        raise ApiError("Unknown result file.", status=404)
    if not (settings.results_dir / name).exists():
        raise ApiError("This result file does not exist or has expired. Run the classification again.",
                       status=404)
    return send_from_directory(settings.results_dir, name, as_attachment=True,
                               download_name="house_price_predictions.csv", mimetype="text/csv")
