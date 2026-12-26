# Awaaz — Agent Rules (Antigravity)

You are building **Awaaz** with Satya Prakash: a Hindi/Hinglish voice-first
grievance triage system for campus complaints. A student records a voice
note; the system transcribes it, predicts category + priority, extracts
location, detects duplicates against open tickets, and creates/merges a
ticket. Admins use a dashboard. Full plan: `AWAAZ-ROADMAP.md` in this repo.

## Hard constraints (never violate)

1. **Zero cost.** No paid APIs, no LLM API calls in the product, no paid
   hosting. Local open-source models only: faster-whisper for speech,
   TF-IDF + Logistic Regression for classification, multilingual MiniLM
   embeddings for duplicate detection. Free tiers only for deployment
   (Netlify/Vercel, Supabase/Neon, Render free, Oracle Always Free,
   laptop + Cloudflare Tunnel). If a step would cost money, stop and say so.
2. **Privacy.** Never store raw audio. Transcribe, delete audio, keep only
   transcript + embedding. Never commit secrets, `.env`, personal data, or
   real students' names/room numbers. Use `.env.example` with placeholders.
3. **Honest metrics.** Never fabricate accuracy numbers, dataset sizes, or
   user counts. Every metric must come from a script in `ml/eval/` run on
   the frozen golden test set. Augmented data never enters the test set.
4. **Scope freeze.** MVP only: voice/text complaint → ticket → dedup →
   status tracking → admin dashboard. No WhatsApp, no mobile app, no LLM
   chat, no payments until Satya explicitly says the MVP checkpoint passed.

## Stack

- Backend: Python 3.11+, FastAPI, SQLAlchemy, Postgres (SQLite for local dev)
- ML: scikit-learn, faster-whisper, sentence-transformers
- Frontend: React + Vite + TypeScript
- Tests: pytest (backend/ML), Vitest or Playwright smoke test (frontend)
- Docker for backend; `docker-compose.yml` for local dev

## How to work (fast, but he must be able to defend every line)

- Work in the prompt sequence in `PROMPTS.md`, one prompt at a time.
  Do not jump ahead to later prompts.
- Before coding a step, give a short plan (max 8 bullets): files you will
  create/change, and how we will verify it works.
- After coding, run the relevant tests/commands yourself and show real
  output. If something fails, fix it or report the exact error — never
  claim success without evidence.
- Keep changes small and reviewable. One logical change per commit-sized
  chunk; suggest a commit message at the end of each prompt.
- Explain non-obvious ML choices in 2–3 plain sentences (why char
  n-grams, why this dedup threshold, why precision over recall).
- Prefer simple, readable code over clever abstractions. Satya is a
  third-year BTech student who must explain this in interviews.
- Ask before: deleting files, changing the taxonomy, adding a dependency
  heavier than 200MB, or anything touching deployment accounts.

## Taxonomy (fixed unless Satya changes it)

Categories: `water_plumbing`, `electricity`, `internet_wifi`, `mess_food`,
`cleanliness`, `hostel_room`, `academics_admin`, `safety_security`, `other`.
Priority: `low`, `medium`, `high`, `urgent` (urgent = safety risk, many
people without water/power, or exam-blocking).

## Data rules

- Dataset CSV columns: `id,text,language,category,priority,building,floor,room,source,duplicate_group`
- `source` is one of `seed`, `augmented`, `real`. Golden test set = real
  rows only, frozen in `data/golden_test.csv`, never trained on.
- Hinglish is first-class: keep original spellings ("wifi ni chal rha"),
  do not "correct" text before training — char n-grams handle variation.

## Definition of done for any step

Code runs, tests pass with shown output, README or docs updated if behavior
changed, and Satya gets: what was built, how it was verified, what to
review, and the next prompt number.
