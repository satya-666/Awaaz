#!/usr/bin/env python3
"""Calibrate the category clarification confidence threshold on the held-out test split.

Loads the saved category model and exact held-out test IDs from ml/models/metadata.json
(verifying zero train/test overlap), prints confidence distributions for correct vs wrong
predictions, and sweeps thresholds 0.20..0.45.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT / "ml" / "models"
META_PATH = MODELS_DIR / "metadata.json"
THRESHOLDS = [0.20, 0.25, 0.30, 0.35, 0.40, 0.45]
LOW_THRESHOLDS = [0.14, 0.15, 0.16, 0.17, 0.18, 0.19]


def summarize(label: str, values: list[float]) -> str:
    if not values:
        return f"  {label:<10} n=0"
    arr = np.asarray(values, dtype=np.float64)
    return (
        f"  {label:<10} n={len(arr):<3} "
        f"min={arr.min():.4f}  p25={np.percentile(arr, 25):.4f}  "
        f"median={np.median(arr):.4f}  mean={arr.mean():.4f}  "
        f"p75={np.percentile(arr, 75):.4f}  max={arr.max():.4f}"
    )


def main() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    dataset_path = ROOT / str(meta["dataset_path"])
    with dataset_path.open("r", encoding="utf-8", newline="") as f:
        rows_by_id = {r["id"]: r for r in csv.DictReader(f)}

    cat_meta = meta["category"]
    train_ids = set(cat_meta["train_ids"])
    test_ids = list(cat_meta["test_ids"])
    overlap = train_ids.intersection(test_ids)
    if overlap:
        raise RuntimeError(f"Train/test leakage detected: {sorted(overlap)}")

    model = joblib.load(MODELS_DIR / str(cat_meta["model_file"]))
    classes = list(model.classes_)

    x_test = [rows_by_id[rid]["text"] for rid in test_ids]
    y_true = [rows_by_id[rid]["category"] for rid in test_ids]
    probs = model.predict_proba(x_test)

    records: list[tuple[float, bool]] = []
    for row_probs, true_label in zip(probs, y_true):
        best_idx = int(np.argmax(row_probs))
        pred_label = str(classes[best_idx])
        conf = float(row_probs[best_idx])
        records.append((conf, pred_label == true_label))

    correct_confs = [c for c, ok in records if ok]
    wrong_confs = [c for c, ok in records if not ok]
    total = len(records)
    total_errors = len(wrong_confs)

    print("=" * 78)
    if meta.get("is_synthetic_baseline"):
        print("SYNTHETIC-SEED BASELINE CALIBRATION (NOT REAL-WORLD ACCURACY)")
        print("Re-run on frozen data/golden_test.csv once real data is collected (P7).")
    print(f"Dataset: {meta['dataset_path']} | Held-out n={total} | Baseline errors={total_errors}/{total}")
    print(f"Baseline auto-accept accuracy (no threshold): {len(correct_confs)}/{total} ({len(correct_confs)/total:.1%})")
    print("=" * 78)

    print("\nCategory confidence distribution (max predict_proba):")
    print(summarize("Correct", correct_confs))
    print(summarize("Wrong", wrong_confs))

    def print_sweep(title: str, values: list[float]) -> None:
        print(f"\n{title}")
        print("-" * 78)
        print(
            f"{'Threshold':>9} {'Asked':>10} {'Clarify %':>10} "
            f"{'Accepted':>10} {'Accept Acc':>12} {'Errors Caught':>16}"
        )
        for th in values:
            asked = [r for r in records if r[0] < th]
            accepted = [r for r in records if r[0] >= th]
            caught_errors = sum(1 for _, ok in asked if not ok)
            accepted_correct = sum(1 for _, ok in accepted if ok)

            clarify_pct = len(asked) / total * 100.0
            accept_acc = (accepted_correct / len(accepted) * 100.0) if accepted else 0.0
            caught_pct = (caught_errors / total_errors * 100.0) if total_errors else 0.0

            print(
                f"{th:>9.2f} "
                f"{f'{len(asked)}/{total}':>10} "
                f"{clarify_pct:>9.1f}% "
                f"{f'{len(accepted)}/{total}':>10} "
                f"{accept_acc:>11.1f}% "
                f"{f'{caught_errors}/{total_errors} ({caught_pct:.1f}%)':>16}"
            )

    print_sweep("Threshold sweep — requested range (0.20–0.45):", THRESHOLDS)
    print_sweep("Supplementary lower range (0.14–0.19, where clarify rate < 25%):", LOW_THRESHOLDS)


if __name__ == "__main__":
    main()
