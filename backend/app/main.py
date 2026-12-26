from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

from app.stt import (
    ALLOWED_CONTENT_TYPES,
    ALLOWED_EXTENSIONS,
    MAX_AUDIO_BYTES,
    AudioValidationError,
    transcribe_audio_bytes,
)

app = FastAPI(title="Awaaz API", version="0.1.0")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transcribe")
async def transcribe_endpoint(file: UploadFile = File(...)) -> dict[str, str | float]:
    """Transcribe an uploaded audio file (max 60s / 10 MB) without persisting it."""
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    if suffix not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type ({content_type or 'unknown'}). Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported content type '{content_type}'.",
        )

    # Read up to MAX_AUDIO_BYTES + 1 so oversized uploads are rejected before buffering fully.
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file exceeds maximum size of {MAX_AUDIO_BYTES // (1024 * 1024)} MB.",
        )

    try:
        result = transcribe_audio_bytes(data, suffix=suffix or ".wav")
    except AudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "transcript": result.transcript,
        "language": result.language,
        "duration": result.duration,
    }

