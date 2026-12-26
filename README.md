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

## Status

Scaffold complete (P0): `/health` endpoint, React/Vite/TS shell, ML directories, data template, Docker Postgres config. No product features implemented yet.
