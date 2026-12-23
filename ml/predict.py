"""Load and run saved EduPredict risk models."""

from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from ml.preprocessing import FEATURE_COLUMNS


MODEL_PATH = Path(__file__).resolve().parents[1] / "saved_models" / "edupredict_model.joblib"
PREPROCESSOR_PATH = Path(__file__).resolve().parents[1] / "saved_models" / "preprocessing.joblib"


def load_model(model_path=None, preprocessor_path=None):
    model_path = Path(model_path or MODEL_PATH)
    preprocessor_path = Path(preprocessor_path or PREPROCESSOR_PATH)
    if not model_path.exists():
        return None
    model = joblib.load(model_path)
    preprocessor = joblib.load(preprocessor_path) if preprocessor_path.exists() else None
    return {"model": model, "preprocessor": preprocessor}


def predict_risk(features, model_path=None, preprocessor_path=None):
    bundle = load_model(model_path, preprocessor_path)
    if bundle is None:
        raise FileNotFoundError("No trained model is available in saved_models.")

    frame = pd.DataFrame([features])
    model = bundle["model"]
    preprocessor = bundle["preprocessor"]
    transformed = preprocessor.transform(frame) if preprocessor is not None else frame
    probability = model.predict_proba(transformed)[0, 1]
    prediction = int(probability >= 0.5)
    return prediction, float(probability)


def explain_risk(features, model_path=None, preprocessor_path=None):
    """Return transparent model information and approximate local contributions."""
    bundle = load_model(model_path, preprocessor_path)
    if bundle is None:
        raise FileNotFoundError("No trained model is available in saved_models.")
    frame = pd.DataFrame([features])
    model = bundle["model"]
    preprocessor = bundle["preprocessor"]
    transformed = preprocessor.transform(frame) if preprocessor is not None else frame

    if hasattr(model, "coef_"):
        coefficients = np.asarray(model.coef_[0], dtype=float)
        values = np.asarray(transformed).reshape(-1)
        local = coefficients * values
        method = "Approximate standardized linear contribution (coefficient × transformed feature value)"
    elif hasattr(model, "feature_importances_"):
        coefficients = np.asarray(model.feature_importances_, dtype=float)
        local = coefficients
        method = "Global feature importance (local values are shown but do not represent instance contributions)"
    else:
        coefficients = np.zeros(len(FEATURE_COLUMNS))
        local = coefficients
        method = "This model does not expose supported local or global importance values"

    global_importance = [
        {"feature": feature, "importance": float(abs(coef))}
        for feature, coef in zip(FEATURE_COLUMNS, coefficients)
    ]
    global_importance.sort(key=lambda item: item["importance"], reverse=True)
    contributions = [
        {
            "feature": feature,
            "actual": float(features.get(feature, 0)),
            "contribution": float(value),
        }
        for feature, value in zip(FEATURE_COLUMNS, local)
    ]
    contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    return {
        "method": method,
        "contributions": contributions,
        "global_importance": global_importance,
        "model_type": type(model).__name__,
    }


def model_status():
    model_path = MODEL_PATH
    metadata_path = model_path.parent / "model_metadata.json"
    if not model_path.exists() or not metadata_path.exists():
        return {"available": False, "reason": "No trained model is available."}
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    return {
        "available": True,
        "source": metadata.get("source"),
        "synthetic_demo": bool(metadata.get("synthetic_demo")),
        "selected_model": metadata.get("selected_model"),
    }
