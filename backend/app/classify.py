"""Lazy-loading wrapper around the trained TF-IDF + Logistic Regression classifiers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_MODELS_DIR = ROOT / "ml" / "models"

_category_model = None
_priority_model = None


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    category_confidence: float
    priority: str
    priority_confidence: float
    top_categories: list[str]


def _load_model(env_var: str, default_filename: str):
    path = Path(os.getenv(env_var, str(DEFAULT_MODELS_DIR / default_filename)))
    if not path.exists():
        raise FileNotFoundError(
            f"Model file not found at {path}. Run `python ml/train_classifier.py` first."
        )
    return joblib.load(path)


def get_models():
    global _category_model, _priority_model
    if _category_model is None:
        _category_model = _load_model("CATEGORY_MODEL_PATH", "category_model.joblib")
    if _priority_model is None:
        _priority_model = _load_model("PRIORITY_MODEL_PATH", "priority_model.joblib")
    return _category_model, _priority_model


def classify_text(text: str) -> ClassificationResult:
    """Predict category and priority with max class probability as confidence."""
    cat_model, prio_model = get_models()

    cat_probs = cat_model.predict_proba([text])[0]
    cat_classes = list(cat_model.classes_)
    cat_ranked = sorted(zip(cat_classes, cat_probs), key=lambda x: x[1], reverse=True)
    best_cat, best_cat_prob = cat_ranked[0]

    prio_probs = prio_model.predict_proba([text])[0]
    prio_classes = list(prio_model.classes_)
    prio_idx = int(prio_probs.argmax())

    return ClassificationResult(
        category=str(best_cat),
        category_confidence=round(float(best_cat_prob), 4),
        priority=str(prio_classes[prio_idx]),
        priority_confidence=round(float(prio_probs[prio_idx]), 4),
        top_categories=[str(c) for c, _ in cat_ranked[:2]],
    )
