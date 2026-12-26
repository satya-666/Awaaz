"""Local speech-to-text service using faster-whisper (CPU, int8, zero cost).

Privacy invariant: raw audio is written only to a short-lived temporary file for
decoding and is ALWAYS deleted in a `finally` block before this function returns.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".ogg", ".opus", ".webm", ".flac"}
ALLOWED_CONTENT_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/ogg",
    "audio/opus",
    "audio/webm",
    "audio/flac",
    "application/octet-stream",
}
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_DURATION_SECONDS = 60.0

_model = None
_loaded_model_size: str | None = None


@dataclass(frozen=True)
class TranscriptionResult:
    transcript: str
    language: str
    duration: float


class AudioValidationError(ValueError):
    """Raised when an uploaded audio file cannot be decoded or violates limits."""


def get_model_size() -> str:
    """Read configured faster-whisper model size from env (default: 'base')."""
    return os.getenv("WHISPER_MODEL_SIZE", "base").strip() or "base"


def get_model(model_size: str | None = None):
    """Lazy-load and cache a single CPU int8 WhisperModel instance."""
    global _model, _loaded_model_size
    size = model_size or get_model_size()
    if _model is None or _loaded_model_size != size:
        from faster_whisper import WhisperModel

        _model = WhisperModel(size, device="cpu", compute_type="int8")
        _loaded_model_size = size
    return _model


def probe_duration_seconds(path: Path) -> float:
    """Return audio duration in seconds using PyAV (bundled with faster-whisper)."""
    import av

    try:
        with av.open(str(path)) as container:
            if not container.streams.audio:
                raise AudioValidationError("File contains no audio stream.")
            if container.duration is not None:
                return float(container.duration) / float(av.time_base)
            stream = container.streams.audio[0]
            if stream.duration is not None and stream.time_base is not None:
                return float(stream.duration * stream.time_base)
            # Fallback: sum decoded frame durations for formats without container metadata
            total = 0.0
            for frame in container.decode(stream):
                if frame.samples and frame.sample_rate:
                    total += frame.samples / frame.sample_rate
            return total
    except AudioValidationError:
        raise
    except Exception as exc:
        raise AudioValidationError(f"Could not decode audio file: {exc}") from exc


def transcribe_file(path: Path, model_size: str | None = None) -> TranscriptionResult:
    """Validate duration and transcribe a local audio file path."""
    duration = probe_duration_seconds(path)
    if duration <= 0:
        raise AudioValidationError("Audio file has zero duration.")
    if duration > MAX_DURATION_SECONDS:
        raise AudioValidationError(
            f"Audio duration {duration:.1f}s exceeds maximum of {MAX_DURATION_SECONDS:.0f}s."
        )

    model = get_model(model_size=model_size)
    segments, info = model.transcribe(
        str(path),
        beam_size=1,
        vad_filter=True,
    )
    text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    reported_duration = float(getattr(info, "duration", duration) or duration)
    language = str(getattr(info, "language", "unknown") or "unknown")

    return TranscriptionResult(
        transcript=text,
        language=language,
        duration=round(reported_duration, 2),
    )


def transcribe_audio_bytes(data: bytes, suffix: str = ".wav") -> TranscriptionResult:
    """Write uploaded bytes to a temp file, transcribe it, and always delete it."""
    if not data:
        raise AudioValidationError("Uploaded audio file is empty.")

    safe_suffix = suffix.lower() if suffix.lower() in ALLOWED_EXTENSIONS else ".wav"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=safe_suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        return transcribe_file(tmp_path)
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
