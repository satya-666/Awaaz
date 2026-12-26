FROM python:3.12-slim

WORKDIR /app

# Install backend dependencies first for better layer caching.
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend code, gazetteer, and trained baseline models (if present in build context).
COPY backend/app ./backend/app
COPY data/gazetteer.json ./data/gazetteer.json
COPY ml/models ./ml/models

ENV PYTHONPATH=/app/backend
ENV WHISPER_MODEL_SIZE=base
ENV CLARIFICATION_THRESHOLD=0.17
ENV PORT=8000

EXPOSE 8000

# Models load lazily on first request so /health responds fast and stays lightweight.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
