from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import stt
from app.main import app

client = TestClient(app)


def test_transcribe_rejects_unsupported_type() -> None:
    response = client.post(
        "/transcribe",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert response.status_code == 415


def test_transcribe_rejects_empty_file() -> None:
    response = client.post(
        "/transcribe",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_transcribe_rejects_oversized_file() -> None:
    big = b"\x00" * (stt.MAX_AUDIO_BYTES + 1)
    response = client.post(
        "/transcribe",
        files={"file": ("big.wav", big, "audio/wav")},
    )
    assert response.status_code == 413


def test_transcribe_rejects_over_60s_duration_and_deletes_temp_file() -> None:
    seen_paths: list[Path] = []

    def fake_probe(path: Path) -> float:
        seen_paths.append(path)
        assert path.exists()
        return 61.5

    with patch("app.stt.probe_duration_seconds", side_effect=fake_probe):
        response = client.post(
            "/transcribe",
            files={"file": ("long.wav", b"RIFFfake", "audio/wav")},
        )

    assert response.status_code == 400
    assert "60s" in response.json()["detail"]
    assert len(seen_paths) == 1
    assert not seen_paths[0].exists()


def test_transcribe_happy_path_and_deletes_temp_file() -> None:
    seen_paths: list[Path] = []

    class FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class FakeInfo:
        language = "hi"
        duration = 4.25

    class FakeModel:
        def transcribe(self, path: str, beam_size: int = 1, vad_filter: bool = True):
            p = Path(path)
            seen_paths.append(p)
            assert p.exists()
            return [FakeSegment("Hostel B me"), FakeSegment("paani nahi aa raha")], FakeInfo()

    with (
        patch("app.stt.probe_duration_seconds", return_value=4.25),
        patch("app.stt.get_model", return_value=FakeModel()),
    ):
        response = client.post(
            "/transcribe",
            files={"file": ("note.wav", b"RIFFfake", "audio/wav")},
        )

    assert response.status_code == 200
    assert response.json() == {
        "transcript": "Hostel B me paani nahi aa raha",
        "language": "hi",
        "duration": 4.25,
    }
    assert len(seen_paths) == 1
    assert not seen_paths[0].exists()
