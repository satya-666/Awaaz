from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.classify import ClassificationResult
from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path):
    """Yield a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_awaaz.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.main.init_db"):
        with TestClient(app) as tc:
            yield tc
    app.dependency_overrides.clear()
    test_engine.dispose()


def _water_cls(confidence: float = 0.85) -> ClassificationResult:
    return ClassificationResult(
        category="water_plumbing",
        category_confidence=confidence,
        priority="high",
        priority_confidence=0.72,
        top_categories=["water_plumbing", "cleanliness"],
    )


def test_happy_path_text_ticket(client: TestClient) -> None:
    with (
        patch("app.main.classify_text", return_value=_water_cls()),
        patch("app.main.embed_text", return_value=[1.0, 0.0, 0.0]),
    ):
        resp = client.post(
            "/tickets",
            json={"text": "Hostel B 3rd floor pe paani nahi aa raha hai"},
        )

    assert resp.status_code == 201
    body = resp.json()
    assert body["action"] == "created"
    ticket = body["ticket"]
    assert ticket["category"] == "water_plumbing"
    assert ticket["priority"] == "high"
    assert ticket["building"] == "Hostel B"
    assert ticket["floor"] == "3"
    assert ticket["status"] == "open"
    assert ticket["reporter_count"] == 1
    assert ticket["possible_duplicate_of"] is None
    assert "embedding" not in ticket

    # GET /tickets/{id} returns the stored ticket
    detail = client.get(f"/tickets/{ticket['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == ticket["id"]


def test_duplicate_auto_merge(client: TestClient) -> None:
    # Cosine similarity between [1.0, 0.0] and [0.9, 0.4359] is ~0.90 (>= 0.80)
    with (
        patch("app.main.classify_text", return_value=_water_cls()),
        patch("app.main.embed_text", side_effect=[[1.0, 0.0], [0.9, 0.4359]]),
    ):
        first = client.post("/tickets", json={"text": "Hostel B 3rd floor water is gone"})
        second = client.post("/tickets", json={"text": "Hostel B third floor no water supply"})

    assert first.status_code == 201
    assert second.status_code == 200
    merged = second.json()
    assert merged["action"] == "merged"
    assert merged["ticket"]["id"] == first.json()["ticket"]["id"]
    assert merged["ticket"]["reporter_count"] == 2
    assert merged["similarity"] >= 0.80

    # Still only one ticket row in DB
    all_tickets = client.get("/tickets").json()
    assert len(all_tickets) == 1


def test_possible_duplicate_flagged_in_review_band(client: TestClient) -> None:
    # Cosine similarity between [1.0, 0.0] and [0.7, 0.7141] is ~0.70 (in 0.60-0.80 band)
    with (
        patch("app.main.classify_text", return_value=_water_cls()),
        patch("app.main.embed_text", side_effect=[[1.0, 0.0], [0.7, 0.7141]]),
    ):
        first = client.post("/tickets", json={"text": "Hostel B 3rd floor tap leaking"})
        second = client.post("/tickets", json={"text": "Hostel B 3rd floor pipe problem"})

    assert first.status_code == 201
    assert second.status_code == 201
    flagged = second.json()
    assert flagged["action"] == "created_possible_duplicate"
    assert flagged["ticket"]["possible_duplicate_of"] == first.json()["ticket"]["id"]
    assert 0.60 <= flagged["similarity"] < 0.80

    only_flagged = client.get("/tickets?possible_duplicate=true").json()
    assert len(only_flagged) == 1
    assert only_flagged[0]["id"] == flagged["ticket"]["id"]


def test_low_confidence_returns_clarification_without_creating_ticket(client: TestClient) -> None:
    # Below default CLARIFICATION_THRESHOLD (0.17) -> ask clarifying question, no DB write
    with patch("app.main.classify_text", return_value=_water_cls(confidence=0.13)):
        resp = client.post("/tickets", json={"text": "bhai issue aa raha hai dekh lo"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["action"] == "needs_clarification"
    assert body["ticket"] is None
    assert body["question"]
    assert body["category_confidence"] == 0.13
    assert client.get("/tickets").json() == []


def test_clarification_threshold_env_override(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # 0.31 is accepted under default 0.17, but rejected when env sets threshold to 0.35
    monkeypatch.delenv("CLARIFICATION_THRESHOLD", raising=False)
    with (
        patch("app.main.classify_text", return_value=_water_cls(confidence=0.31)),
        patch("app.main.embed_text", return_value=[1.0, 0.0]),
    ):
        accepted = client.post("/tickets", json={"text": "Hostel B 3rd floor paani band"})
    assert accepted.status_code == 201
    assert accepted.json()["action"] == "created"

    monkeypatch.setenv("CLARIFICATION_THRESHOLD", "0.35")
    with patch("app.main.classify_text", return_value=_water_cls(confidence=0.31)):
        clarify = client.post("/tickets", json={"text": "Hostel B 3rd floor paani band"})
    assert clarify.status_code == 200
    assert clarify.json()["action"] == "needs_clarification"


def test_status_update_and_filter(client: TestClient) -> None:
    with (
        patch("app.main.classify_text", return_value=_water_cls()),
        patch("app.main.embed_text", return_value=[1.0, 0.0]),
    ):
        created = client.post("/tickets", json={"text": "Hostel A 2nd floor water leak"}).json()["ticket"]

    patch_resp = client.patch(f"/tickets/{created['id']}/status", json={"status": "in_progress"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "in_progress"

    filtered = client.get("/tickets?status=in_progress&building=Hostel+A").json()
    assert len(filtered) == 1
    assert filtered[0]["id"] == created["id"]

    # Missing ticket -> 404
    assert client.patch("/tickets/9999/status", json={"status": "resolved"}).status_code == 404


def test_hotspot_counts(client: TestClient) -> None:
    elec_cls = ClassificationResult(
        category="electricity",
        category_confidence=0.88,
        priority="medium",
        priority_confidence=0.65,
        top_categories=["electricity", "hostel_room"],
    )
    with (
        patch("app.main.classify_text", side_effect=[_water_cls(), _water_cls(), elec_cls]),
        patch("app.main.embed_text", side_effect=[[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]]),
    ):
        t1 = client.post("/tickets", json={"text": "Hostel B 3rd floor no water"}).json()["ticket"]
        # Merges into t1 (same category, location, sim=1.0) -> reporter_count=2
        client.post("/tickets", json={"text": "Hostel B 3rd floor paani band"})
        # Separate ticket in Hostel A (electricity)
        client.post("/tickets", json={"text": "Hostel A room 214 fan broken"})

    # Resolve Hostel B ticket? Keep open so open_tickets=2
    stats_resp = client.get("/stats/hotspots")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_tickets"] == 2
    assert stats["open_tickets"] == 2
    assert stats["total_reports"] == 3

    by_bld = {item["building"]: item for item in stats["by_building"]}
    assert by_bld["Hostel B"]["ticket_count"] == 1
    assert by_bld["Hostel B"]["reporter_count"] == 2
    assert by_bld["Hostel A"]["ticket_count"] == 1
    assert by_bld["Hostel A"]["reporter_count"] == 1

    # Sanity check ID returned matches merged ticket
    assert t1["id"] == 1
