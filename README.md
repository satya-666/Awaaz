# Awaaz

A Hindi/Hinglish voice-first grievance triage system that turns campus voice notes into structured, routed, deduplicated complaint tickets in seconds — built with local open-source models and zero running cost.

## Architecture

```text
React + Vite + TS (Netlify/Vercel free)
   │  audio upload / text
FastAPI backend
   ├─ faster-whisper (base/small, int8, CPU)   → transcript
   ├─ TF-IDF + Logistic Regression (custom)    → category, priority
   ├─ Gazetteer + regex                        → location entities
   ├─ multilingual MiniLM embeddings (local)   → duplicate detection
   └─ Template replies (Hindi/English)
Postgres (local Docker / Supabase / Neon free) — transcripts + embeddings only, NO audio stored
```

> **Privacy & cost rules:** Raw audio is never stored (transcribe, delete audio, keep transcript + embedding). No paid APIs or LLM API calls.

## Repository layout

```text
Awaaz/
├── backend/            # FastAPI app + tests
├── frontend/           # React + Vite + TypeScript app
├── ml/
│   ├── train/          # Training scripts
│   └── eval/           # Evaluation & benchmark scripts
├── data/               # CSV schema template (and future labeled datasets)
├── docker-compose.yml  # Local Postgres 16
├── .env.example        # Placeholder environment variables
├── AGENTS.md           # Project rules & constraints
├── AWAAZ-ROADMAP.md    # Full build roadmap
└── PROMPTS.md          # Step-by-step build sequence
```

## Local setup

Copy the placeholder environment file first:

```bash
cp .env.example .env
```

### 1. Local Postgres (optional for scaffold, used in ticket pipeline)

```bash
docker compose up -d
```

### 2. Backend (FastAPI)

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Health check:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

Run tests:

```bash
cd backend
.venv/bin/pytest
```

### 3. Frontend (React + Vite + TypeScript)

```bash
cd frontend
npm install
npm run dev
```

Production build check:

```bash
cd frontend
npm run build
```

## Features

- Voice (Hindi/Hinglish/English) or text complaint submission with
  transcript preview and edit-before-submit
- Category + priority prediction with calibrated low-confidence
  clarification instead of guessing
- Gazetteer + regex location extraction (building, floor, room;
  Hinglish and Devanagari aliases)
- Duplicate detection: multilingual embeddings + location-conflict
  guard; auto-merge only when same category, compatible location, and
  similarity ≥ 0.80; 0.60–0.80 flagged as possible duplicate for admin
  review
- Ticket status tracking and admin dashboard with hotspot counts
- Hindi/English UI toggle; mobile-first
- Privacy: raw audio is transcribed and deleted, never stored

## Evaluation

See [EVALUATION.md](EVALUATION.md). Current numbers are clearly-labeled
synthetic-seed baselines (category macro F1 0.53, dedup precision 1.00
at threshold 0.80 with location guard, Whisper base RTF 0.14x on CPU);
final metrics will be measured on a frozen real-only golden test set
after the campus pilot.

## Deployment

See [DEPLOY.md](DEPLOY.md) — zero-cost options: laptop + Cloudflare
Tunnel (pilot), Oracle Always Free ARM VM (always-on), Render free
(demo), frontend on Netlify/Vercel, Postgres on Supabase/Neon free.

## Status

**Live demo:** https://awaaz-app.netlify.app (frontend, Netlify free) +
https://awaaz-api-xvml.onrender.com (backend, Render free Docker) +
Neon free Postgres — total running cost ₹0. Note: Render free sleeps
when idle, so the first request after a break takes ~50s to wake.

P0–P8 complete (scaffold, seed dataset + labeling guide, baseline
classifier, faster-whisper STT, location extraction + dedup, ticket
pipeline API, React frontend, evaluation harness, deployment).
Verified live: text complaint creates a categorized ticket and an
identical resubmission auto-merges as a duplicate.

Deployment note: the multilingual MiniLM embedding weights (~470MB)
OOM-kill 512MB free-tier instances, so the Render demo runs a
lightweight TF-IDF hashing embedding fallback
(`EMBEDDING_BACKEND=tfidf`, same cosine + category + location-guard
logic); local/Oracle deployments use full MiniLM via fastembed ONNX.
Campus pilot with real complaints is next, then final golden-set
evaluation and portfolio packaging.
