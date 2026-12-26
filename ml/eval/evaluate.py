#!/usr/bin/env python3
"""Evaluate saved baseline category and priority classifiers on the held-out 20% split."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import joblib
from sklearn.metrics import classification_report, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT / "ml" / "models"
META_PATH = MODELS_DIR / "metadata.json"
PRIORITY_ORDER = ["low", "medium", "high", "urgent"]


def format_confusion_matrix(labels: list[str], matrix: list[list[int]]) -> str:
    """Render an aligned text confusion matrix (rows = true, cols = predicted)."""
    short_map = {lbl: lbl[:10] for lbl in labels}
    col_w = max(max(len(s) for s in short_map.values()), 4)
    row_w = max(len(lbl) for lbl in labels) + 2

    header = " " * row_w + " ".join(f"{short_map[lbl]:>{col_w}}" for lbl in labels)
    lines = ["Rows = true label, Cols = predicted label", header]
    for lbl, row in zip(labels, matrix):
        cells = " ".join(f"{val:>{col_w}}" for val in row)
        lines.append(f"{lbl:<{row_w}}{cells}")
    return "\n".join(lines)


def evaluate_target(
    rows_by_id: dict[str, dict[str, str]],
    target: str,
    target_meta: dict[str, object],
    ordered_labels: list[str] | None = None,
) -> None:
    """Load a saved model and print macro F1, per-class F1, and confusion matrix."""
    train_ids = set(target_meta["train_ids"])  # type: ignore[arg-type]
    test_ids = list(target_meta["test_ids"])  # type: ignore[arg-type]

    overlap = train_ids.intersection(test_ids)
    if overlap:
        raise RuntimeError(f"Train/test ID leakage detected for {target}: {sorted(overlap)}")

    model = joblib.load(MODELS_DIR / str(target_meta["model_file"]))
    x_test = [rows_by_id[row_id]["text"] for row_id in test_ids]
    y_true = [rows_by_id[row_id][target] for row_id in test_ids]
    y_pred = model.predict(x_test)

    labels = ordered_labels if ordered_labels else sorted(set(y_true) | set(y_pred))
    macro_f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
    weighted_f1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    matrix = confusion_matrix(y_true, y_pred, labels=labels).tolist()

    print("\n" + "=" * 72)
    print(f"MODEL: {target.upper()}  (n_test={len(test_ids)}, n_train={len(train_ids)})")
    print("=" * 72)
    print(f"Macro F1:    {macro_f1:.4f}")
    print(f"Weighted F1: {weighted_f1:.4f}")
    print("\nPer-class metrics:")
    print(classification_report(y_true, y_pred, labels=labels, digits=4, zero_division=0))
    print("Confusion matrix:")
    print(format_confusion_matrix(labels, matrix))

    # Show exact misclassified examples to support error analysis
    errors = [
        (row_id, true_lbl, pred_lbl, rows_by_id[row_id]["text"])
        for row_id, true_lbl, pred_lbl in zip(test_ids, y_true, y_pred)
        if true_lbl != pred_lbl
    ]
    print(f"\nMisclassified ({len(errors)}/{len(test_ids)}):")
    for row_id, true_lbl, pred_lbl, text in errors:
        print(f"  [id={row_id}] true={true_lbl} pred={pred_lbl} | {text}")


def main() -> None:
    if not META_PATH.exists():
        raise FileNotFoundError(
            f"Missing {META_PATH}. Run `python ml/train_classifier.py` first."
        )

    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    dataset_path = ROOT / str(meta["dataset_path"])
    with dataset_path.open("r", encoding="utf-8", newline="") as f:
        rows_by_id = {r["id"]: r for r in csv.DictReader(f)}

    print("=" * 72)
    if meta.get("is_synthetic_baseline"):
        print("WARNING: SYNTHETIC-SEED BASELINE METRICS (NOT REAL-WORLD ACCURACY)")
        print("Dataset contains synthetic source=seed rows only; duplicate pairs and")
        print("hard negatives share phrasing across rows in a random 80/20 split.")
    else:
        print("EVALUATION METRICS")
    print(f"Dataset: {meta['dataset_path']} | Total rows: {meta['total_rows']} | Seed: {meta['seed']}")
    print(f"Source counts: {meta['source_counts']}")
    print("=" * 72)

    evaluate_target(rows_by_id, "category", meta["category"])
    evaluate_target(rows_by_id, "priority", meta["priority"], ordered_labels=PRIORITY_ORDER)


if __name__ == "__main__":
    main()
