#!/usr/bin/env python3
"""Train baseline TF-IDF (word + char_wb) + Logistic Regression classifiers for Awaaz.

Trains two separate models on data/complaints.csv:
1. Category classifier (9 fixed categories)
2. Priority classifier (low / medium / high / urgent)

Saves joblib pipelines and split metadata to ml/models/.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "complaints.csv"
MODELS_DIR = ROOT / "ml" / "models"
SEED = 42
TEST_SIZE = 0.2


def load_dataset(path: Path) -> list[dict[str, str]]:
    """Read complaints CSV rows as dicts."""
    with path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"Dataset is empty: {path}")
    return rows


def build_pipeline() -> Pipeline:
    """Combine word (1-2) and char_wb (3-5) TF-IDF features with balanced LogReg.

    Char n-grams handle Hinglish spelling variation ("wifi"/"wi-fi", "nhi"/"ni",
    "paani"/"pani") without spell-correcting student text; balanced class weights
    stop larger classes from drowning out smaller ones like `other` or `urgent`.
    """
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    lowercase=True,
                ),
            ),
            (
                "char_wb",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    sublinear_tf=True,
                    lowercase=True,
                ),
            ),
        ]
    )
    classifier = LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=SEED,
    )
    return Pipeline(
        [
            ("features", features),
            ("clf", classifier),
        ]
    )


def train_target(
    rows: list[dict[str, str]],
    target: str,
    output_path: Path,
) -> dict[str, object]:
    """Perform a stratified 80/20 split, fit the pipeline, and save it."""
    ids = [r["id"] for r in rows]
    texts = [r["text"] for r in rows]
    labels = [r[target] for r in rows]

    x_train, x_test, y_train, y_test, ids_train, ids_test = train_test_split(
        texts,
        labels,
        ids,
        test_size=TEST_SIZE,
        random_state=SEED,
        stratify=labels,
    )

    model = build_pipeline()
    model.fit(x_train, y_train)
    joblib.dump(model, output_path)

    return {
        "model_file": output_path.name,
        "train_size": len(x_train),
        "test_size": len(x_test),
        "train_ids": ids_train,
        "test_ids": ids_test,
        "classes": sorted(set(labels)),
    }


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_dataset(DATA_PATH)
    source_counts = dict(sorted(Counter(r["source"] for r in rows).items()))

    category_meta = train_target(rows, "category", MODELS_DIR / "category_model.joblib")
    priority_meta = train_target(rows, "priority", MODELS_DIR / "priority_model.joblib")

    metadata = {
        "dataset_path": str(DATA_PATH.relative_to(ROOT)),
        "total_rows": len(rows),
        "seed": SEED,
        "test_size": TEST_SIZE,
        "source_counts": source_counts,
        "is_synthetic_baseline": source_counts.get("real", 0) == 0,
        "category": category_meta,
        "priority": priority_meta,
    }
    meta_path = MODELS_DIR / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Trained baseline models on {DATA_PATH.relative_to(ROOT)} ({len(rows)} rows)")
    print(f"Source counts: {source_counts}")
    if metadata["is_synthetic_baseline"]:
        print("NOTE: Synthetic-seed dataset only — do NOT treat scores as real-world accuracy.")
    print(
        f"Saved category model: {category_meta['model_file']} "
        f"(train={category_meta['train_size']}, test={category_meta['test_size']})"
    )
    print(
        f"Saved priority model: {priority_meta['model_file']} "
        f"(train={priority_meta['train_size']}, test={priority_meta['test_size']})"
    )
    print(f"Saved split metadata: {meta_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
