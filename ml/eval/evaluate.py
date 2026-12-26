#!/usr/bin/env python3
"""Unified evaluation script for Awaaz.

Uses data/golden_test.csv (real-source rows only) when available and non-empty.
If data/golden_test.csv has no real rows yet, falls back to the held-out 20%
synthetic-seed split and labels all numbers PLACEHOLDER (not real-world accuracy).
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, f1_score

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.dedup import embed_texts, locations_conflict  # noqa: E402
from app.extract import extract_location  # noqa: E402

MODELS_DIR = ROOT / "ml" / "models"
META_PATH = MODELS_DIR / "metadata.json"
GOLDEN_PATH = ROOT / "data" / "golden_test.csv"
DEDUP_THRESHOLD = 0.80
DEFAULT_CLARIFY_THRESHOLD = 0.17


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    if not META_PATH.exists():
        raise FileNotFoundError(f"Missing {META_PATH}. Run `python ml/train_classifier.py` first.")

    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    clarify_th = float(os.getenv("CLARIFICATION_THRESHOLD", str(DEFAULT_CLARIFY_THRESHOLD)))

    # Check if frozen real-only golden_test.csv exists and has real rows
    golden_rows: list[dict[str, str]] = []
    if GOLDEN_PATH.exists():
        golden_rows = [r for r in load_rows(GOLDEN_PATH) if r.get("source") == "real"]

    is_placeholder = len(golden_rows) == 0

    if is_placeholder:
        all_rows = load_rows(ROOT / str(meta["dataset_path"]))
        rows_by_id = {r["id"]: r for r in all_rows}
        cat_test_ids = list(meta["category"]["test_ids"])
        prio_test_ids = list(meta["priority"]["test_ids"])
        cat_rows = [rows_by_id[i] for i in cat_test_ids]
        prio_rows = [rows_by_id[i] for i in prio_test_ids]
        loc_rows = all_rows
        dedup_rows = [r for r in all_rows if int(r["id"]) <= 120]
    else:
        cat_rows = golden_rows
        prio_rows = golden_rows
        loc_rows = golden_rows
        dedup_rows = golden_rows

    cat_model = joblib.load(MODELS_DIR / str(meta["category"]["model_file"]))
    prio_model = joblib.load(MODELS_DIR / str(meta["priority"]["model_file"]))

    print("=" * 74)
    if is_placeholder:
        print("PLACEHOLDER EVALUATION (SYNTHETIC-SEED SPLIT — NOT REAL-WORLD ACCURACY)")
        print("No source=real rows found in data/golden_test.csv yet.")
    else:
        print(f"FINAL GOLDEN TEST SET EVALUATION (n={len(golden_rows)} real rows)")
    print("=" * 74)

    # 1. Category macro F1 + per-class F1 + clarification rate
    x_cat = [r["text"] for r in cat_rows]
    y_cat_true = [r["category"] for r in cat_rows]
    cat_probs = cat_model.predict_proba(x_cat)
    cat_classes = list(cat_model.classes_)
    y_cat_pred = [str(cat_classes[int(np.argmax(p))]) for p in cat_probs]
    max_confs = [float(np.max(p)) for p in cat_probs]
    clarify_count = sum(1 for c in max_confs if c < clarify_th)
    clarify_rate = clarify_count / len(cat_rows)

    cat_macro_f1 = f1_score(y_cat_true, y_cat_pred, average="macro", zero_division=0)
    print(f"\n[1] Category Macro F1 (n={len(cat_rows)}): {cat_macro_f1:.4f}")
    print(classification_report(y_cat_true, y_cat_pred, digits=4, zero_division=0))
    print(f"Clarification rate (@ {clarify_th:.2f}): {clarify_count}/{len(cat_rows)} ({clarify_rate:.4%})")

    # 2. Priority accuracy
    x_prio = [r["text"] for r in prio_rows]
    y_prio_true = [r["priority"] for r in prio_rows]
    y_prio_pred = prio_model.predict(x_prio)
    prio_acc = accuracy_score(y_prio_true, y_prio_pred)
    prio_macro_f1 = f1_score(y_prio_true, y_prio_pred, average="macro", zero_division=0)
    print(f"\n[2] Priority Accuracy (n={len(prio_rows)}): {prio_acc:.4f} (Macro F1: {prio_macro_f1:.4f})")

    # 3. Dedup precision & recall at 0.80 with location guard
    groups: dict[str, list[dict[str, str]]] = {}
    ordered_gids: list[str] = []
    for r in dedup_rows:
        gid = r.get("duplicate_group", "").strip()
        if gid:
            if gid not in groups:
                groups[gid] = []
                ordered_gids.append(gid)
            groups[gid].append(r)

    hn_rows = [r for r in dedup_rows if 81 <= int(r["id"]) <= 120] if is_placeholder else []
    id_to_idx = {r["id"]: i for i, r in enumerate(dedup_rows)}
    vectors = embed_texts([r["text"] for r in dedup_rows])
    locs = {r["id"]: extract_location(r["text"]) for r in dedup_rows}

    tp = fp = fn = 0
    for gid in ordered_gids:
        pair = groups[gid]
        if len(pair) < 2:
            continue
        a, b = pair[0], pair[1]
        sim = float(vectors[id_to_idx[a["id"]]] @ vectors[id_to_idx[b["id"]]])
        conflict = locations_conflict(locs[a["id"]], locs[b["id"]])
        pred = (sim >= DEDUP_THRESHOLD) and (not conflict)
        if pred:
            tp += 1
        else:
            fn += 1

    for gid, hn in zip(ordered_gids, hn_rows):
        anchor = groups[gid][0]
        sim = float(vectors[id_to_idx[anchor["id"]]] @ vectors[id_to_idx[hn["id"]]])
        conflict = locations_conflict(locs[anchor["id"]], locs[hn["id"]])
        if (sim >= DEDUP_THRESHOLD) and (not conflict):
            fp += 1

    dedup_prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    dedup_rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    print(f"\n[3] Dedup (@ {DEDUP_THRESHOLD:.2f} + location guard): TP={tp} FP={fp} FN={fn} | Precision={dedup_prec:.4f} | Recall={dedup_rec:.4f}")

    # 4. Location extraction accuracy
    b_ok = b_tot = f_ok = f_tot = r_ok = r_tot = 0
    for r in loc_rows:
        loc = extract_location(r["text"])
        if r["building"]:
            b_tot += 1
            if (loc.building or "") == r["building"]:
                b_ok += 1
        if r["floor"]:
            f_tot += 1
            if (loc.floor or "") == r["floor"]:
                f_ok += 1
        if r["room"]:
            r_tot += 1
            if (loc.room or "") == r["room"]:
                r_ok += 1
    print(f"\n[4] Location Extraction Accuracy (n={len(loc_rows)}):")
    print(f"    Building: {b_ok}/{b_tot} ({b_ok / b_tot:.4%})")
    print(f"    Floor:    {f_ok}/{f_tot} ({f_ok / f_tot:.4%})")
    print(f"    Room:     {r_ok}/{r_tot} ({r_ok / r_tot:.4%})")

    # 5. Pipeline text latency (classify + extract + embed)
    sample_texts = [r["text"] for r in cat_rows[:20]]
    latencies: list[float] = []
    for txt in sample_texts:
        t0 = time.perf_counter()
        cat_model.predict_proba([txt])
        prio_model.predict_proba([txt])
        extract_location(txt)
        embed_texts([txt])
        latencies.append(time.perf_counter() - t0)
    median_nlp_s = float(np.median(latencies))
    # Whisper base measured RTF = 0.14x on 4.86s clip -> ~4.20s projected for 30s clip
    est_30s_s = 0.14 * 30.0 + median_nlp_s
    print(f"\n[5] Latency:")
    print(f"    Median NLP pipeline (classify+extract+embed): {median_nlp_s:.4f}s")
    print(f"    Projected 30s clip end-to-end (0.14x Whisper base RTF * 30s + NLP): {est_30s_s:.4f}s (ESTIMATED from 4.86s clip, not a 30s clip)")


if __name__ == "__main__":
    main()
