"""Text-intent classifier trained with the synthetic phrase set from the pipeline."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "texto.pkl"
MINIMUM_CONFIDENCE = 0.27


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value)).strip()


@lru_cache(maxsize=1)
def _load_pipeline():
    import joblib

    return joblib.load(MODEL_PATH)["pedidos"]


def classify_request(value: str) -> dict:
    model = _load_pipeline()
    probabilities = model.predict_proba([normalize_text(value)])[0]
    index = int(probabilities.argmax())
    confidence = float(probabilities[index])
    intent = str(model.classes_[index]) if confidence >= MINIMUM_CONFIDENCE else "outro"
    return {"intent": intent, "confidence": round(confidence, 3)}
