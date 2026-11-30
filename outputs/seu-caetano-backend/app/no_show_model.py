"""Small inference wrapper for the synthetic no-show model from the pipeline."""

import json
from functools import lru_cache
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = BACKEND_ROOT / "models" / "modelo_faltas.pkl"
METRICS_PATH = BACKEND_ROOT / "models" / "metricas.json"


@lru_cache(maxsize=1)
def _load_model():
    # Imports are lazy so the rest of the API can still start if ML dependencies
    # have not yet been installed in a local environment.
    import joblib

    return joblib.load(MODEL_PATH)


@lru_cache(maxsize=1)
def get_model_metrics() -> dict:
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


def predict_probabilities(rows: list[dict]) -> list[float]:
    if not rows:
        return []
    import pandas as pd

    package = _load_model()
    columns = package["numericas"] + package["categoricas"]
    features = pd.DataFrame(rows, columns=columns)
    return [float(value) for value in package["modelo"].predict_proba(features)[:, 1]]


def risk_band(probability: float) -> str:
    thresholds = _load_model()["limiares"]
    if probability >= thresholds["alto"]:
        return "elevada"
    if probability >= thresholds["medio"]:
        return "moderada"
    return "baixa"
