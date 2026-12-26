FROM python:3.12-slim

WORKDIR /app

# Install backend dependencies first for better layer caching.
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend code and gazetteer.
COPY backend/app ./backend/app
COPY data/gazetteer.json ./data/gazetteer.json

# Trained classifier files (ml/models/*.joblib) are gitignored, so a fresh
# clone / Render / Oracle build would have no models. Train them at image
# build time from the committed seed dataset instead (takes seconds).
COPY data/complaints.csv ./data/complaints.csv
COPY ml/train_classifier.py ./ml/train_classifier.py
RUN mkdir -p ml/models && python ml/train_classifier.py

# Pre-download the Whisper tiny model into the image so the first voice
# request after a cold start does not spend ~60-90s fetching it from
# Hugging Face (measured 2026-12-26: frontend timed out at 65s while
# transcription eventually returned 200 after ~90s).
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('tiny', device='cpu', compute_type='int8')"

ENV PYTHONPATH=/app/backend
ENV WHISPER_MODEL_SIZE=tiny
ENV CLARIFICATION_THRESHOLD=0.17
ENV PORT=8000

EXPOSE 8000

# Models load lazily on first request so /health responds fast and stays lightweight.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
