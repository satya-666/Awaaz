# Awaaz — Zero-Cost Deployment Guide

Everything in this guide uses **free tiers and local open-source models only (₹0/month)**.
Never commit `.env`, database URLs, or tokens — paste secrets **only** into your local `.env` file or platform dashboards, never into chat.

> **Important note on trained models:** `ml/models/*.joblib` are gitignored. On a fresh server/VM, either run `python ml/train_classifier.py` once (trains in seconds from `data/complaints.csv`) or copy your trained `.joblib` files onto the host before starting the API.

---

## Architecture in production

```text
Frontend: Netlify or Vercel (free, HTTPS)
   │  VITE_API_BASE_URL (https://...)
Backend:  (1) Laptop + Cloudflare Tunnel  OR
          (2) Oracle Always Free ARM VM (Docker)  OR
          (3) Render free demo (512 MB RAM caveat below)
   │  DATABASE_URL (postgresql+psycopg://...)
Database: Supabase free (500 MB) or Neon free Postgres
```

Health endpoint: `GET /health` → `{"status": "ok"}` (does **not** load ML models, so uptime checks stay instant and low-memory).

---

## Step A — Free Postgres Database (Supabase or Neon)

Pick **one**:

### Option A1: Neon free Postgres (scales to zero, no manual pause)
1. Go to https://neon.tech → Sign up with GitHub (free).
2. Click **New Project** → Name it `awaaz` → Pick the nearest region (e.g., Singapore `ap-southeast-1` for India).
3. On the project dashboard, click **Connection string** → copy the `postgresql://...` URI.
4. Store it **only** in your local `.env` or backend host dashboard as `DATABASE_URL`.
   - Awaaz auto-normalizes `postgres://` / `postgresql://` → `postgresql+psycopg://` and enables `pool_pre_ping=True` to reconnect cleanly after idle scale-to-zero.

### Option A2: Supabase free Postgres (500 MB)
1. Go to https://supabase.com → Sign up with GitHub (free).
2. Click **New Project** → Name `awaaz`, pick nearest region (e.g., Mumbai `ap-south-1`), save the database password in your password manager.
3. Click **Connect** → **Session pooler** (recommended for IPv4 networks) or **Direct connection** → copy the `postgresql://...` URI.
4. Paste it directly into your backend `.env` / host dashboard as `DATABASE_URL`.
   - *Free-tier caveat:* Supabase pauses free projects after ~1 week of inactivity — unpause from the dashboard before demos or campus pilot.

---

## Step B — Frontend (Netlify or Vercel free tier)

Both auto-deploy over HTTPS (which also lets phones use `MediaRecorder` microphone access).

### Option B1: Netlify (recommended if you already use it)
1. Go to https://app.netlify.com → **Add new site** → **Import an existing project** → GitHub → select your `awaaz` repo.
2. Build settings (pre-configured in [frontend/netlify.toml](frontend/netlify.toml)):
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
3. Under **Site configuration → Environment variables**, add:
   - `VITE_API_BASE_URL` = your backend HTTPS URL (no trailing slash, e.g., `https://xxxx.trycloudflare.com`)
4. Click **Deploy site**. Copy the final `https://<your-site>.netlify.app` URL — you will put this in the backend's `ALLOWED_ORIGINS`.

### Option B2: Vercel
1. Go to https://vercel.com/new → Import your `awaaz` GitHub repo.
2. Set **Root Directory** to `frontend` ([frontend/vercel.json](frontend/vercel.json) is already included).
3. Under **Environment Variables**, add `VITE_API_BASE_URL` = your backend HTTPS URL.
4. Click **Deploy** and copy your `https://<your-site>.vercel.app` URL for `ALLOWED_ORIGINS`.

> After setting/changing `VITE_API_BASE_URL`, trigger a **redeploy** — Vite bakes `VITE_*` variables into the static JS bundle at build time.

---

## Step C — Backend Options (in recommended order)

### 1. Laptop + Cloudflare Tunnel (BEST for campus pilot)
Fast CPU, plenty of RAM for `faster-whisper` (`base` or `small`) + full multilingual MiniLM, ₹0 cost, HTTPS URL works directly on students' phones.

1. Set your backend environment in repo-root `.env` (copy from `.env.example`):
   - `DATABASE_URL` = your Supabase/Neon URI (or leave unset for local SQLite `awaaz.db`)
   - `WHISPER_MODEL_SIZE=base`
   - `CLARIFICATION_THRESHOLD=0.17`
   - `ALLOWED_ORIGINS=https://<your-site>.netlify.app,http://localhost:5173`
2. Start the backend locally:
   ```bash
   cd backend
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. Install `cloudflared` (free, no account needed for quick tunnels):
   ```bash
   brew install cloudflare/cloudflare/cloudflared
   cloudflared tunnel --url http://localhost:8000
   ```
4. Copy the printed `https://xxxx-xxxx.trycloudflare.com` URL and verify:
   ```bash
   curl https://xxxx-xxxx.trycloudflare.com/health
   # {"status":"ok"}
   ```
5. Put that URL in Netlify/Vercel as `VITE_API_BASE_URL` and redeploy the frontend.
   - *Note:* Quick tunnel URLs change each restart; keep the terminal open during pilot hours, or set up a free named Cloudflare Tunnel if you own a domain.

---

### 2. Oracle Always Free ARM VM with Docker (BEST for always-on hosting)
Oracle Cloud's Always Free Ampere A1 tier gives up to 4 ARM OCPUs / 24 GB RAM (capacity varies by region) — enough to run Docker with `faster-whisper` `base`/`small` and full MiniLM comfortably 24/7.

1. Create an account at https://cloud.oracle.com (requires a card for identity check only; stay strictly inside **Always Free** shapes).
2. **Compute → Instances → Create instance**:
   - Image: **Ubuntu 22.04 / 24.04 Minimal (aarch64)**
   - Shape: **VM.Standard.A1.Flex** (mark **Always Free eligible**, e.g., 2 OCPU / 12 GB RAM or 4 OCPU / 24 GB RAM)
   - Download the SSH private key (`ssh-key.key`) and save it safely on your laptop (never commit it).
3. In your VCN **Security List**, allow ingress on TCP port `80` and `443` (or `8000` temporarily for testing).
4. SSH into the VM and install Docker:
   ```bash
   ssh -i /path/to/ssh-key.key ubuntu@<VM_PUBLIC_IP>
   sudo apt update && sudo apt install -y docker.io git
   sudo usermod -aG docker ubuntu
   ```
5. Clone the repo and create `.env` on the VM (never paste secrets in chat):
   ```bash
   git clone https://github.com/<your-user>/awaaz.git
   cd awaaz
   cp .env.example .env
   nano .env   # set DATABASE_URL, ALLOWED_ORIGINS, WHISPER_MODEL_SIZE=base
   ```
6. Train/copy models, build, and run with [backend/Dockerfile](backend/Dockerfile) from repo root:
   ```bash
   # Ensure ml/models/*.joblib exist before building (train locally or in a venv, then copy in)
   docker build -f backend/Dockerfile -t awaaz-backend .
   docker run -d --name awaaz-api --restart unless-stopped \
     --env-file .env -p 8000:8000 awaaz-backend
   curl http://localhost:8000/health
   ```
7. Put HTTPS in front of port `8000` (e.g., **Caddy** reverse proxy if you have a domain, or **Cloudflare Tunnel** on the VM) so phone browsers allow `MediaRecorder`.

---

### 3. Render Free Tier (PUBLIC DEMO ONLY — 512 MB RAM caveat)
> **Critical memory & spin-down warning:**
> - Render free tier has **512 MB RAM total** and **spins down after 15 min idle** (~1 minute wake-up — the frontend shows a waking-up banner automatically).
> - The fp32 `paraphrase-multilingual-MiniLM-L12-v2` weights alone are **~470 MB**, before Python, PyTorch, `faster-whisper`, and FastAPI overhead — so running the full fp32 embedding path on Render free **will likely OOM**.
> - **Mitigations in order (zero cost):**
>   1. Set `WHISPER_MODEL_SIZE=tiny` (smallest Whisper model, ~75 MB weights). Models load **lazily** on first request (already implemented in `stt.py`, `classify.py`, and `dedup.py`), so `/health` stays lightweight.
>   2. Swap embeddings to the **quantized ONNX q8** build (~118 MB) of MiniLM and re-benchmark precision before trusting it on Render.
>   3. If it still exceeds 512 MB RSS, keep full MiniLM embeddings on your laptop/Oracle host and use char n-gram TF-IDF cosine as a labeled demo-only dedup fallback on Render.

Dashboard steps (when using Render as a public demo):
1. Go to https://dashboard.render.com → **New +** → **Web Service** → Connect your GitHub `awaaz` repo.
2. Runtime: **Python 3** (or **Docker** pointing to `backend/Dockerfile` from repo root).
   - If using Python runtime:
     - **Build Command:** `pip install -r backend/requirements.txt && python ml/train_classifier.py`
     - **Start Command:** `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Plan: **Free** (512 MB RAM).
4. **Environment Variables** (enter directly in Render dashboard):
   - `DATABASE_URL` = Supabase/Neon Postgres URI
   - `ALLOWED_ORIGINS` = `https://<your-site>.netlify.app`
   - `WHISPER_MODEL_SIZE` = `tiny`
   - `CLARIFICATION_THRESHOLD` = `0.17`
5. Set **Health Check Path** to `/health`.
6. Deploy, verify `curl https://<your-app>.onrender.com/health`, and update `VITE_API_BASE_URL` on Netlify/Vercel.

---

## Pre-launch checklist
- [ ] `GET /health` returns `{"status":"ok"}` over HTTPS
- [ ] `ALLOWED_ORIGINS` matches your exact Netlify/Vercel domain (no typos)
- [ ] `VITE_API_BASE_URL` points to your backend HTTPS URL and frontend was redeployed
- [ ] Test one voice note from a **phone** over HTTPS (verifies mic permission + CORS + STT + DB insert)
- [ ] Confirm `.env` and `ml/models/` are NOT committed (`git status`)
- [ ] Confirm raw audio is NOT saved anywhere on disk or in Postgres
