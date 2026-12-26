# Awaaz — Zero-Cost Build Roadmap

**For:** Satya Prakash · **Goal:** a deployed, unique AI/ML project that helps land a good AI/ML internship
**Budget:** ₹0 LLM cost, ₹0 deployment cost · **Timeline:** 5 weeks (assumes roughly 1.5–2 hrs/day; stretch weeks if needed, sequence matters more than calendar)

## The product in one line

A student records a Hindi/Hinglish voice note — *"Hostel B ke third floor par paani nahi aa raha, kal se problem hai"* — and Awaaz turns it into a structured, routed, deduplicated complaint ticket in seconds. Admins see a dashboard of hotspots; students track status without filling forms.

## Why this wins interviews

1. Real Indian problem, vernacular-first — most student projects are English-only Kaggle clones.
2. Real users: pilot on your own campus (Newton School of Technology). Even 100 real tickets beat any public dataset story.
3. Real ML you trained and evaluated yourself: classifier + duplicate detection, with honest metrics.
4. Full system: speech → NLP → embeddings → API → dashboard → deployment, all in your existing FastAPI + React stack.
5. Zero running cost is itself a design story: local open-source models, no LLM dependency.

## Scope: MVP vs later

**MVP (build this, nothing more):**
- Record/upload voice note (max 60s) or type text
- Transcription (Hindi/Hinglish/English)
- Category + priority prediction with confidence
- Location extraction (building/hostel, floor, room if mentioned)
- Duplicate detection against open tickets; merge with a reporter count
- Ticket creation, status tracking for the student
- Admin dashboard: list, filter, hotspot counts, status updates
- Low-confidence path: ask one clarifying question instead of guessing

**Later (only after MVP is live and evaluated):** WhatsApp interface, photo attachments, SLA breach prediction, Hindi voice replies (TTS), multi-campus support.

**Explicitly out of scope:** LLM chat, payments, native mobile app, SMS.

## Architecture (all ₹0)

```
React (Netlify/Vercel free)
   │  audio upload / text
FastAPI backend
   ├─ faster-whisper (base/small, int8, CPU)   → transcript
   ├─ TF-IDF + Logistic Regression (yours)     → category, priority
   ├─ Gazetteer + regex                        → location entities
   ├─ multilingual MiniLM embeddings (local)   → duplicate detection
   └─ Template replies (Hindi/English)
Postgres (Supabase/Neon free) — transcripts + embeddings only, NO audio stored
```

| Piece | Choice | Cost | Notes |
|---|---|---|---|
| Speech-to-text | faster-whisper base/small int8 | ₹0 | Local CPU inference; benchmark both sizes |
| Classifier | TF-IDF (word+char n-grams) + Logistic Regression | ₹0 | Char n-grams help Hinglish spelling variation |
| Embeddings | paraphrase-multilingual-MiniLM-L12-v2 | ₹0 | Local; fp32 weights alone are ~470MB — use the quantized ONNX (q8, ~118MB) build, especially on small-RAM hosts (see memory note below) |
| Backend | FastAPI + Docker | ₹0 | Your existing skill |
| Frontend | React (Vite) on Netlify/Vercel free | ₹0 | You already use Netlify |
| Database | Supabase free (500MB) or Neon free | ₹0 | Supabase pauses after ~1 week idle; Neon scales to zero |
| Backend hosting | Laptop + Cloudflare Tunnel (pilot) / Oracle Always Free ARM VM (always-on) / Render free (demo link) | ₹0 | Render free: 512MB RAM, spins down after 15 min, ~1 min wake — demo only |
| Training | Colab/Kaggle free GPU | ₹0 | Classifier trains on CPU in seconds anyway |

**Warnings:** Hugging Face Spaces Docker hosting is no longer free for new free accounts (needs PRO); older tutorials are stale. Free tiers change — recheck before relying on any of them. Never store raw audio: transcribe, delete, keep transcript + embedding (privacy + storage).

**Memory budget note (added 25 Dec 2026):** Render free gives 512MB RAM total, and the fp32 MiniLM weights alone are ~470MB — before faster-whisper, FastAPI, and runtime overhead — so the full fp32 stack will not fit there and would likely OOM. Two zero-cost fixes, in order: (1) run embeddings from the quantized ONNX q8 build (~118MB) via ONNX Runtime instead of the fp32 sentence-transformers/torch path, and benchmark dedup precision against fp32 on your duplicate pairs before trusting it; (2) if it still doesn't fit comfortably, keep full embeddings on the laptop/Oracle host and use char n-gram TF-IDF cosine as the dedup fallback on the Render demo only, labeled as such. Either way, measure peak RSS locally in Week 2 — don't discover this at deploy time in Week 4.

## Taxonomy (start with 8 categories)

`water_plumbing`, `electricity`, `internet_wifi`, `mess_food`, `cleanliness`, `hostel_room`, `academics_admin`, `safety_security`, plus `other`.

Priority: `low` / `medium` / `high` / `urgent`. Urgent = safety risk, no water/power for many people, exam-blocking issue. Write a one-page labeling guide with 3 examples per category before labeling anything — consistency beats volume.

## Data plan (the part that makes or breaks the project)

Target: **800–1,200 labeled complaints** by end of Week 2, growing during pilot.

1. **Seed set (you write, ~300):** write complaints the way students actually speak — Hinglish, mixed script, abbreviations ("wifi ni chal rha", "mess me khana thanda tha"). Cover every category × priority × location pattern.
2. **Paraphrase augmentation (~300):** rephrase seed items manually or with templates; vary hostel names, floors, times. Mark augmented rows in the CSV (`source=augmented`) so you can exclude them from the test set.
3. **Real collection (~200–400):** Google Form + voice-note collection from friends/hostel mates with consent. Real phrasing is gold. Anonymize names/room numbers of individuals.
4. **Duplicate pairs:** deliberately create 100+ pairs of same-issue-different-words complaints, and 100 hard negatives (same category, different location/issue). This is your dedup evaluation set.
5. **Golden test set:** freeze 200 real (non-augmented) items before training anything. Never train on them. Every metric you quote comes from here.

Use `complaints-template.csv` in this folder. Columns: `id, text, language, category, priority, building, floor, room, source, duplicate_group`.

## Week-by-week plan

### Week 1 — Data + baselines
- [ ] Write labeling guide + taxonomy; create repo with README skeleton
- [ ] Write 300 seed complaints; collect first 100 real ones via form
- [ ] Baseline classifier: TF-IDF + Logistic Regression; report macro F1 + per-class F1 on a validation split
- [ ] Benchmark faster-whisper tiny/base/small on 20 recorded Hindi/Hinglish clips: word error feel + seconds per 30s clip on your laptop CPU
- **Checkpoint:** baseline F1 number written down; whisper size chosen with data, not vibes

### Week 2 — ML core
- [ ] Grow dataset to 800+; freeze 200-item golden test set
- [ ] Improve classifier: char n-grams, class weights, calibration; compare vs a small transformer (e.g. MuRIL/IndicBERT fine-tune on Colab) — keep whichever wins on golden set vs latency
- [ ] Location extractor: gazetteer of campus buildings/hostels + regex for floor/room; test on 50 examples
- [ ] Duplicate detection: embeddings + cosine threshold tuned on your duplicate pairs; report precision/recall at chosen threshold
- [ ] Priority model or rules+classifier hybrid; document urgent-case handling
- **Checkpoint:** evaluation table v1 (category macro F1, priority accuracy, dedup precision/recall, location extraction accuracy)

### Week 3 — Backend API
- [ ] FastAPI endpoints: `POST /tickets` (audio or text), `GET /tickets`, `GET /tickets/{id}`, `PATCH /tickets/{id}/status`, `GET /stats/hotspots`
- [ ] Pipeline: audio → whisper → classifier → location → dedup check → ticket or merge
- [ ] Confidence thresholds: below X, return clarifying question instead of creating a wrong ticket
- [ ] Postgres schema; store transcript + embedding, delete audio after transcription
- [ ] Tests: API tests + pipeline tests with sample audio/text fixtures
- **Checkpoint:** end-to-end curl demo works; median voice-to-ticket latency measured

### Week 4 — Frontend + deploy
- [ ] React UI: record button (MediaRecorder), transcript preview with edit-before-submit, ticket status page
- [ ] Admin dashboard: filters, hotspot counts, duplicate groups, status actions
- [ ] Deploy frontend (Netlify/Vercel), backend (laptop+Cloudflare Tunnel for pilot; Oracle Always Free if capacity available; Render free as public demo link)
- [ ] Error states: silent audio, non-complaint speech, unsupported language, backend asleep (Render wake-up message)
- **Checkpoint:** a friend can use it from their phone without your help

### Week 5 — Pilot + evaluation + portfolio
- [ ] Pilot: get 20–50 students to file real complaints over 5–7 days; log every failure
- [ ] Error analysis: top 3 failure modes, fix the cheapest one, re-measure on golden set
- [ ] Final evaluation report in README: dataset size/sources, metrics table, latency, cost = ₹0 breakdown, limitations
- [ ] 90-second demo video: voice note → ticket → duplicate merge → dashboard hotspot
- [ ] Resume bullets + LinkedIn post with demo link and one honest metric
- **Checkpoint:** live link + video + metrics you can defend line by line

## Evaluation targets (aim, don't fabricate)

- Category macro F1 ≥ 0.80 on golden set (report actual, whatever it is)
- Duplicate detection precision ≥ 0.90 (false merges are worse than missed merges)
- Location extraction accuracy ≥ 0.85 where location is mentioned
- Median voice-to-ticket latency < 15s on free CPU for a 30s clip
- Pilot: 100+ real tickets, duplicate-merge rate, % tickets auto-routed correctly (admin confirms)

If a number misses target, report it with the error analysis. Interviewers trust honest numbers with reasons far more than suspicious 99% claims.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Hinglish spelling chaos hurts classifier | Char n-grams + real collected data + augmentation |
| Whisper mishears names/places | Gazetteer post-correction; show transcript for edit before submit |
| Free backend sleeps (Render) / DB pauses (Supabase) | Pilot on laptop+tunnel or Oracle VM; wake-up UX message; keep DB active during pilot |
| Not enough real data | Seed + augmentation for training; golden set stays real-only |
| Privacy complaints | Consent for voice collection, delete audio, anonymize, no individual room-level public display |
| Scope creep (WhatsApp, app, LLM) | MVP list above is frozen until Week 5 checkpoint passes |

## Resume bullets you're building toward (fill real numbers)

- Built Awaaz, a Hindi/Hinglish voice-first grievance system (faster-whisper + custom TF-IDF/LogReg classifier + multilingual embedding dedup; FastAPI/React/Postgres) piloted on campus with N real tickets from M students.
- Achieved X macro F1 on category classification and Y precision on duplicate detection on a frozen 200-item real-world test set; median voice-to-ticket latency Zs on CPU.
- Designed for zero running cost: local open-source models, no LLM APIs, free-tier deployment; audio deleted after transcription for privacy.

## Interview questions to prepare

1. Why not just use an LLM API? (cost, latency, control, evaluation, offline potential)
2. How did you handle Hinglish code-mixing? (char n-grams, real data, error examples)
3. Precision vs recall in dedup — which did you optimize and why?
4. What breaks first at 10,000 tickets/day? (embedding search → ANN index, whisper queue, DB)
5. How do you know it's actually helping? (pilot metrics, admin confirmation rate, time-to-route vs manual)
6. Privacy: voice data handling and consent.

## First three actions (today)

1. Create the GitHub repo `awaaz` with this roadmap as the initial README plan.
2. Write the labeling guide and first 50 seed complaints.
3. Record 10 sample voice notes on your phone (Hindi, Hinglish, English, noisy background) — your first whisper benchmark set.
