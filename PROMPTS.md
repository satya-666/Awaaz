# Awaaz — Antigravity Prompt Sequence

How to use: paste **one prompt at a time** into Antigravity's agent panel.
Wait for it to finish, check the verification output, review the diff,
commit, then paste the next. Do not paste all prompts at once — small
steps keep the free weekly quota alive and keep you able to explain the code.

Quota-saving rules:
- One prompt = one session goal. Start a new conversation per prompt so
  context stays small.
- If the agent starts rewriting unrelated files, stop it and say:
  "Stay inside this prompt's scope. Revert unrelated changes."
- Ask for plans before code on big steps (P3, P5, P6) — approving a plan
  is cheaper than fixing a wrong implementation.

---

## P0 — Repo scaffold

```
Read AGENTS.md and AWAAZ-ROADMAP.md first. Then scaffold the Awaaz repo:
backend/ (FastAPI app with health endpoint), frontend/ (React+Vite+TS),
ml/ (train/eval folders), data/ (with complaints-template.csv copied in),
docker-compose.yml for local Postgres, .env.example, .gitignore, and a
README with the project one-liner, architecture diagram in text, and
local run instructions. Install dependencies, run the backend health
check and frontend build, and show me the real output. Do not build
features yet.
```

Done when: backend `/health` returns ok, frontend builds, README exists.

## P1 — Seed dataset + labeling guide

```
Create data/LABELING-GUIDE.md from the taxonomy in AGENTS.md: definition
and 3 examples per category, priority rules with examples, and edge-case
rules (multi-issue complaints, sarcasm, no location mentioned). Then
generate 300 seed complaints in data/complaints.csv following the CSV
schema: realistic Hindi/Hinglish/English mix as students actually type,
varied buildings/floors, all categories and priorities covered, including
40 duplicate pairs with shared duplicate_group values and 40 hard
negatives (same category, different location). Mark source=seed. Show me
class distribution counts. These are synthetic seeds — say so in the guide.
```

Done when: 300 rows, balanced-ish classes, distribution printed.
Your job after: read 30 random rows, fix labels that feel wrong. This is
your data judgment — do not skip it.

## P2 — Baseline classifier + evaluation

```
Build ml/train_classifier.py: TF-IDF (word n-grams 1-2 + char_wb n-grams
3-5) + Logistic Regression with class_weight=balanced, predicting
category; and a second model for priority. Split stratified 80/20 with a
fixed seed, save models to ml/models/, and write ml/eval/evaluate.py that
prints macro F1, per-class F1, and a confusion matrix for both models.
Run both and show me the real numbers. Explain in 3 sentences what the
confusion matrix says our weakest categories are and why.
```

Done when: metrics printed from a real run; weakest classes identified.

## P3 — Speech-to-text service

```
First give me a short plan, then implement backend/app/stt.py using
faster-whisper with model size configurable via env (default "base",
int8, CPU). Add POST /transcribe accepting an audio upload (max 60s,
validate type/size), returning transcript + detected language + duration.
Delete the audio file after transcription — never persist it. Add a
benchmark script ml/eval/bench_whisper.py that runs tiny/base/small on
sample clips in data/audio_samples/ and reports seconds-per-clip. Test
with a sample clip and show output. No paid APIs anywhere.
```

Done when: a Hindi/Hinglish clip transcribes end-to-end via the API.
Your job: record 10 real voice notes (quiet, noisy, fast speech) into
data/audio_samples/ and run the benchmark — pick model size from data.

## P4 — Location extraction + duplicate detection

```
Implement backend/app/extract.py: gazetteer-based building detection
(config file data/gazetteer.json with campus buildings/hostels and common
Hinglish aliases) plus regex for floor and room number. Then implement
backend/app/dedup.py using sentence-transformers
paraphrase-multilingual-MiniLM-L12-v2 embeddings with cosine similarity
against open tickets. Write ml/eval/eval_dedup.py that tunes the
similarity threshold on the duplicate pairs and hard negatives in
data/complaints.csv and reports precision/recall at thresholds
0.70/0.75/0.80/0.85. Run it, show the table, and recommend a threshold
prioritizing precision. Explain the precision/recall tradeoff in plain words.
```

Done when: threshold chosen from a real precision/recall table.

## P5 — Ticket pipeline API

```
First give me a short plan, then build the ticket pipeline. Postgres
schema (SQLAlchemy, SQLite fallback for local dev): tickets table with
transcript, category, priority, building, floor, room, status,
reporter_count, embedding, confidence scores, timestamps. Endpoints:
POST /tickets (audio or text; runs STT if audio, classifier, extractor,
dedup check; merges into existing open ticket if duplicate, else creates;
if category confidence is below 0.45, return a clarifying question
instead of creating a ticket), GET /tickets with filters,
GET /tickets/{id}, PATCH /tickets/{id}/status, GET /stats/hotspots.
Write pytest tests for: happy path text ticket, duplicate merge,
low-confidence clarification, status update, hotspot counts. Run tests
and show output.
```

Done when: all tests pass; curl demo of create + duplicate merge shown.

## P6 — Frontend

```
First give me a short plan, then build the React frontend: (1) complaint
page with record button (MediaRecorder), audio preview, transcript shown
for edit-before-submit, category/priority/location shown after submit,
and duplicate-merge message when merged; (2) my-tickets status page;
(3) admin dashboard with filters, hotspot counts by building/category,
duplicate groups, and status actions. Hindi/English toggle for UI labels.
Handle error states: silent audio, backend asleep/slow (show a waking-up
message), unsupported browser recording. Keep design clean and mobile-first.
Build it and show me screenshots or a description of each screen working
against the local backend.
```

Done when: you can file a complaint from your phone browser on local network.

## P7 — Golden test set + final evaluation

```
Help me freeze data/golden_test.csv: real-source rows only, never used in
training. Update ml/eval/evaluate.py to report final metrics on the
golden set only: category macro F1 + per-class F1, priority accuracy,
dedup precision/recall at our threshold, location extraction accuracy,
and median end-to-end latency for a 30s clip. Generate an EVALUATION.md
with the results table, dataset composition, known failure modes with
examples, and limitations. Do not round or inflate any number.
```

Done when: EVALUATION.md exists with numbers from a real run.
Your job: collect real complaints (form + friends) so the golden set is
genuinely real. No real data = no credible metrics.

## P8 — Zero-cost deployment

```
Prepare deployment with zero cost: frontend to Netlify/Vercel free tier,
database to Supabase or Neon free Postgres, backend options documented in
DEPLOY.md in this order: (1) laptop + Cloudflare Tunnel for campus pilot,
(2) Oracle Always Free ARM VM with Docker, (3) Render free tier as public
demo (note 512MB RAM and spin-down; use whisper tiny/base and lazy model
loading). Add production env handling, CORS for the frontend domain, and
a /health endpoint. Walk me through each account step I must click myself;
never ask me to paste secrets into chat — I will put them in .env /
platform dashboards directly.
```

Done when: public demo link works; pilot path documented.

## P9 — Portfolio packaging

```
Rewrite README.md as a portfolio page: problem, demo GIF/video placeholder,
architecture, dataset story, evaluation table from EVALUATION.md, zero-cost
design decisions, limitations, and how to run locally. Draft 3 resume
bullets using only measured numbers, and a 90-second demo script:
voice note in Hinglish -> ticket created -> second student reports same
issue -> merged -> admin dashboard hotspot. Flag any claim we cannot
back with evidence.
```

Done when: README + bullets contain only defensible claims.

---

## If Antigravity gets stuck or quota runs out

- Paste the exact error back to Muse (here) with the prompt number.
- Quota resets weekly on the free plan — use waiting time for data
  collection (real complaints), which no agent can do for you.
- Never let the agent "fix" a failing metric by editing the test set.
