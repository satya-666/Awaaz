"""Multilingual duplicate detection using ONNX embeddings + cosine similarity.

Uses `paraphrase-multilingual-MiniLM-L12-v2` locally via fastembed
(ONNX runtime, zero API cost). The ONNX build avoids pulling in PyTorch,
which OOM-killed the 512MB Render free instance when combined with
faster-whisper. Embeddings are L2-normalized so cosine similarity
equals the dot product.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from app.extract import Location

DEFAULT_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_THRESHOLD = 0.80  # Placeholder until tuned by ml/eval/eval_dedup.py

_model = None
_loaded_model_name: str | None = None


@dataclass(frozen=True)
class DuplicateCandidate:
    ticket_id: str | int
    embedding: Sequence[float]
    building: str | None = None
    floor: str | None = None
    room: str | None = None


@dataclass(frozen=True)
class DuplicateMatch:
    ticket_id: str | int
    score: float


def get_embedding_model_name() -> str:
    return os.getenv("EMBEDDING_MODEL_NAME", DEFAULT_MODEL_NAME).strip() or DEFAULT_MODEL_NAME


def get_model(model_name: str | None = None):
    """Lazy-load and cache the fastembed (ONNX) embedding model."""
    global _model, _loaded_model_name
    name = model_name or get_embedding_model_name()
    if _model is None or _loaded_model_name != name:
        from fastembed import TextEmbedding

        # fastembed model ids are namespaced, e.g.
        # "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2".
        fastembed_name = name if "/" in name else f"sentence-transformers/{name}"
        _model = TextEmbedding(model_name=fastembed_name)
        _loaded_model_name = name
    return _model


_hashing_vectorizer = None


def _embed_texts_tfidf(texts: list[str]) -> np.ndarray:
    """Lightweight fallback embeddings for memory-constrained hosts.

    The multilingual MiniLM ONNX weights (~470MB) OOM-kill 512MB free-tier
    instances on load. HashingVectorizer char n-grams need no download and
    a few MB of RAM. Dedup quality is lower (especially cross-script), but
    the category + location-conflict guards still prevent false merges.
    Enable with EMBEDDING_BACKEND=tfidf (used on Render free demo; local /
    Oracle deployments keep MiniLM). Note: embedding dimension differs
    from MiniLM, so do not mix backends against the same ticket database.
    """
    global _hashing_vectorizer
    if _hashing_vectorizer is None:
        from sklearn.feature_extraction.text import HashingVectorizer

        _hashing_vectorizer = HashingVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            n_features=4096,
            alternate_sign=False,
            norm="l2",
            lowercase=True,
        )
    matrix = _hashing_vectorizer.transform(texts)
    return np.asarray(matrix.todense(), dtype=np.float32)


def embed_texts(texts: list[str], model_name: str | None = None) -> np.ndarray:
    """Return L2-normalized float32 embeddings of shape (len(texts), dim)."""
    if os.getenv("EMBEDDING_BACKEND", "").strip().lower() == "tfidf":
        return _embed_texts_tfidf(texts)
    model = get_model(model_name=model_name)
    vectors = np.asarray(list(model.embed(texts)), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    return vectors / norms


def embed_text(text: str, model_name: str | None = None) -> list[float]:
    """Embed a single text string and return it as a JSON-serializable float list."""
    return embed_texts([text], model_name=model_name)[0].tolist()


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two 1D vectors."""
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def locations_conflict(loc_a: Location, loc_b: Location) -> bool:
    """Return True if two locations explicitly specify DIFFERENT building, floor, or room.

    Missing fields (None / empty) are treated as unknown, NOT a conflict.
    This prevents false merges like Hostel B floor 3 vs Hostel D floor 1.
    """
    for field_a, field_b in (
        (loc_a.building, loc_b.building),
        (loc_a.floor, loc_b.floor),
        (loc_a.room, loc_b.room),
    ):
        a = (field_a or "").strip().lower()
        b = (field_b or "").strip().lower()
        if a and b and a != b:
            return True
    return False


def find_duplicate(
    embedding: Sequence[float],
    candidates: Sequence[DuplicateCandidate],
    threshold: float = DEFAULT_THRESHOLD,
    location: Location | None = None,
    require_location_compat: bool = True,
) -> DuplicateMatch | None:
    """Return the highest-scoring open-ticket duplicate above threshold, or None."""
    best: DuplicateMatch | None = None
    for cand in candidates:
        if require_location_compat and location is not None:
            cand_loc = Location(building=cand.building, floor=cand.floor, room=cand.room)
            if locations_conflict(location, cand_loc):
                continue
        score = cosine_similarity(embedding, cand.embedding)
        if score >= threshold and (best is None or score > best.score):
            best = DuplicateMatch(ticket_id=cand.ticket_id, score=round(score, 4))
    return best
