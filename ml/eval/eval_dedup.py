#!/usr/bin/env python3
"""Evaluate multilingual MiniLM duplicate detection thresholds on data/complaints.csv.

Uses the 40 duplicate pairs (IDs 1..80, shared duplicate_group) as positives and
the 40 hard negatives (IDs 81..120, same category & similar phrasing, different
location) paired against their corresponding duplicate group's first row as
negatives. Reports Precision/Recall/F1 at 0.70, 0.75, 0.80, and 0.85 for:
  1. Pure embedding cosine similarity
  2. Embedding cosine similarity + extracted-location conflict guard

Also reports location extraction accuracy on rows with labeled locations.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.dedup import embed_texts, locations_conflict  # noqa: E402
from app.extract import extract_location  # noqa: E402

DATA_PATH = ROOT / "data" / "complaints.csv"
THRESHOLDS = [0.70, 0.75, 0.80, 0.85]


def score_pairs(
    pairs: list[tuple[float, int, bool]],
    threshold: float,
    use_location_guard: bool,
) -> tuple[int, int, int, float, float, float]:
    tp = fp = fn = 0
    for sim, label, conflict in pairs:
        pred = (sim >= threshold) and (not (use_location_guard and conflict))
        if pred and label == 1:
            tp += 1
        elif pred and label == 0:
            fp += 1
        elif not pred and label == 1:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return tp, fp, fn, precision, recall, f1


def print_table(title: str, pairs: list[tuple[float, int, bool]], use_location_guard: bool) -> None:
    print(f"\n{title}")
    print("-" * 68)
    print(f"{'Threshold':>9} {'TP':>5} {'FP':>5} {'FN':>5} {'Precision':>11} {'Recall':>9} {'F1':>9}")
    for th in THRESHOLDS:
        tp, fp, fn, prec, rec, f1 = score_pairs(pairs, th, use_location_guard=use_location_guard)
        print(f"{th:>9.2f} {tp:>5} {fp:>5} {fn:>5} {prec:>11.4f} {rec:>9.4f} {f1:>9.4f}")


def eval_extractor(rows: list[dict[str, str]]) -> None:
    b_total = b_ok = f_total = f_ok = r_total = r_ok = 0
    for row in rows:
        loc = extract_location(row["text"])
        if row["building"]:
            b_total += 1
            if (loc.building or "") == row["building"]:
                b_ok += 1
        if row["floor"]:
            f_total += 1
            if (loc.floor or "") == row["floor"]:
                f_ok += 1
        if row["room"]:
            r_total += 1
            if (loc.room or "") == row["room"]:
                r_ok += 1
    print("\nLocation extractor accuracy on data/complaints.csv (synthetic seed):")
    print(f"  Building: {b_ok}/{b_total} ({b_ok / b_total:.1%})")
    print(f"  Floor:    {f_ok}/{f_total} ({f_ok / f_total:.1%})")
    print(f"  Room:     {r_ok}/{r_total} ({r_ok / r_total:.1%})")


def main() -> None:
    with DATA_PATH.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    # Build positive pairs (40 duplicate groups)
    groups: dict[str, list[dict[str, str]]] = {}
    ordered_group_ids: list[str] = []
    for row in rows:
        gid = row["duplicate_group"].strip()
        if gid:
            if gid not in groups:
                groups[gid] = []
                ordered_group_ids.append(gid)
            groups[gid].append(row)

    # Hard negatives: IDs 81..120 correspond 1:1 with the 40 duplicate groups in order
    hn_rows = [r for r in rows if 81 <= int(r["id"]) <= 120]
    assert len(ordered_group_ids) == 40, f"Expected 40 dup groups, got {len(ordered_group_ids)}"
    assert len(hn_rows) == 40, f"Expected 40 hard negatives, got {len(hn_rows)}"

    # Embed only the rows involved (IDs 1..120 = 120 texts)
    subset = [r for r in rows if int(r["id"]) <= 120]
    id_to_idx = {r["id"]: i for i, r in enumerate(subset)}
    print(f"Embedding {len(subset)} rows with paraphrase-multilingual-MiniLM-L12-v2...")
    vectors = embed_texts([r["text"] for r in subset])
    extracted_locs = {r["id"]: extract_location(r["text"]) for r in subset}

    pos_pairs: list[tuple[float, int, bool]] = []
    for gid in ordered_group_ids:
        a, b = groups[gid]
        sim = float(vectors[id_to_idx[a["id"]]] @ vectors[id_to_idx[b["id"]]])
        conflict = locations_conflict(extracted_locs[a["id"]], extracted_locs[b["id"]])
        pos_pairs.append((sim, 1, conflict))

    neg_pairs: list[tuple[float, int, bool]] = []
    for gid, hn in zip(ordered_group_ids, hn_rows):
        anchor = groups[gid][0]
        sim = float(vectors[id_to_idx[anchor["id"]]] @ vectors[id_to_idx[hn["id"]]])
        conflict = locations_conflict(extracted_locs[anchor["id"]], extracted_locs[hn["id"]])
        neg_pairs.append((sim, 0, conflict))

    all_pairs = pos_pairs + neg_pairs

    pos_sims = [s for s, _, _ in pos_pairs]
    neg_sims = [s for s, _, _ in neg_pairs]
    print("\n" + "=" * 68)
    print("SYNTHETIC-SEED DEDUP EVALUATION (NOT REAL-WORLD ACCURACY)")
    print(f"Pairs: {len(pos_pairs)} positives + {len(neg_pairs)} hard negatives = {len(all_pairs)}")
    print(f"Positive cosine similarity:      min={min(pos_sims):.3f}  mean={sum(pos_sims)/len(pos_sims):.3f}  max={max(pos_sims):.3f}")
    print(f"Hard-negative cosine similarity: min={min(neg_sims):.3f}  mean={sum(neg_sims)/len(neg_sims):.3f}  max={max(neg_sims):.3f}")
    print(f"Hard-negative pairs caught by location conflict guard: {sum(1 for _, _, c in neg_pairs if c)}/{len(neg_pairs)}")
    print(f"Positive pairs falsely blocked by location conflict:   {sum(1 for _, _, c in pos_pairs if c)}/{len(pos_pairs)}")
    print("=" * 68)

    print_table("1) PURE EMBEDDING COSINE SIMILARITY (no location guard)", all_pairs, use_location_guard=False)
    print_table("2) EMBEDDING COSINE + EXTRACTED-LOCATION CONFLICT GUARD", all_pairs, use_location_guard=True)

    eval_extractor(rows)


if __name__ == "__main__":
    main()
