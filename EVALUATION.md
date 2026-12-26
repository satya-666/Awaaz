# Awaaz — Evaluation

> **Status: PLACEHOLDER numbers.** Everything below was measured on the
> synthetic seed dataset (`data/complaints.csv`, 300 rows, `source=seed`)
> or a synthetic audio clip. These are baseline sanity numbers, **not
> real-world accuracy**. Final numbers will replace this table after the
> campus pilot, measured on a frozen real-only `data/golden_test.csv`
> that was never trained on. Run `python ml/eval/evaluate.py` — it
> automatically switches to golden-set mode when real rows exist and
> labels synthetic runs PLACEHOLDER until then.

## Dataset (current)

- 300 synthetic seed complaints (Hindi 49 / Hinglish 160 / English 91),
  9 categories (26–38 rows each), 4 priorities.
- 40 duplicate pairs + 40 hard negatives for dedup tuning.
- Real pilot data: **not yet collected** (target: 200+ real complaints,
  frozen golden test set of real rows only).

## Baseline results (synthetic seed, stratified 80/20, seed 42)

| Component | Metric | Result |
|---|---|---|
| Category classifier (TF-IDF word+char_wb → LogReg) | Macro F1 (60 held-out) | 0.5267 |
| Priority classifier | Macro F1 | 0.5766 |
| Priority: urgent class | F1 | 0.7778 |
| Weakest categories | `other` F1 0.00, cleanliness 0.31, electricity 0.43 | — |
| Duplicate detection (MiniLM cosine + location guard, thr 0.80) | Precision / Recall (40+40 pairs) | 1.0000 / 0.0250 |
| Location extraction | Building / Floor / Room accuracy | 88.3% / 47.6% / 84.4% |
| Speech-to-text (faster-whisper base, int8, CPU) | RTF on 4.86s synthetic English clip | 0.14x |
| Clarification threshold | Calibrated on held-out split | 0.17 |

## Key findings so far

1. **Pure embedding dedup fails on cross-script Hinglish.** Hard negatives
   (same language, swapped building) had higher mean cosine similarity
   (0.716) than true duplicate pairs written across scripts (0.485),
   because multilingual MiniLM handles native scripts better than
   Romanized Hinglish. A location-conflict guard (never merge tickets
   naming different buildings/floors/rooms) raised precision at
   threshold 0.80 from 0.0435 to 1.0000. Recall is low on synthetic
   cross-script pairs; real Whisper transcripts use a consistent script,
   so dedup will be re-measured on real pairs.
2. **`other` is not learnable as a class** (F1 0) — it is a catch-all of
   unrelated topics. The system handles it via low-confidence
   clarification instead of predicting `other`.
3. **Clarification threshold must be calibrated, not guessed.** A correct
   prediction scored 0.41 confidence, below an initial 0.45 threshold;
   held-out calibration set the threshold to 0.17.
4. **Floor extraction misses are mostly annotation artifacts** — CSV rows
   where floor was inferred from room number but never stated in text.
   The extractor now infers floor from 3-digit room numbers.

## Limitations

- No real user data yet; all metrics will change on the golden set.
- Whisper benchmark used one synthetic English clip; Hindi/Hinglish
  accuracy and the tiny/base/small choice are unproven until real voice
  notes are benchmarked.
- Classifier trained on 300 synthetic rows only; expect large gains from
  real + augmented data.
- Render free tier (512MB RAM) cannot load the MiniLM embedding weights
  (~470MB) — measured OOM kills on 2026-12-26, even via fastembed ONNX
  without PyTorch. The live demo (awaaz-app.netlify.app) therefore runs
  a TF-IDF hashing embedding fallback (`EMBEDDING_BACKEND=tfidf`); dedup
  numbers above are MiniLM on synthetic pairs and do not describe the
  fallback. Laptop + Cloudflare Tunnel or Oracle Always Free ARM runs
  full MiniLM.

## Next evaluation steps

1. Collect real complaints via the deployed pilot; label per
   `data/LABELING-GUIDE.md`; freeze `data/golden_test.csv` (real only).
2. Re-run `ml/eval/evaluate.py`, `ml/eval/eval_dedup.py`, and
   `ml/eval/bench_whisper.py` on real data/clips; replace this table.
3. Error analysis: top 3 failure modes, fix the cheapest, re-measure.
