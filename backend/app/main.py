import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.classify import classify_text
from app.db import get_db, init_db
from app.dedup import cosine_similarity, embed_text, locations_conflict
from app.extract import Location, extract_location
from app.models import Ticket
from app.schemas import (
    HotspotBucket,
    HotspotStatsResponse,
    TicketOut,
    TicketStatusUpdate,
    TicketSubmitResponse,
)
from app.stt import (
    ALLOWED_CONTENT_TYPES,
    ALLOWED_EXTENSIONS,
    MAX_AUDIO_BYTES,
    AudioValidationError,
    transcribe_audio_bytes,
)

# Calibrated on held-out synthetic-seed test split (ml/eval/calibrate_threshold.py):
# 0.17 keeps clarification rate at 23.3% while catching 46.2% of errors.
# Re-tune on frozen golden_test.csv once real data is collected (P7).
DEFAULT_CLARIFICATION_THRESHOLD = 0.17
AUTO_MERGE_THRESHOLD = 0.80
POSSIBLE_DUP_THRESHOLD = 0.60
ACTIVE_STATUSES = ("open", "in_progress")


def get_clarification_threshold() -> float:
    """Read CLARIFICATION_THRESHOLD from env (default: 0.17)."""
    raw = os.getenv("CLARIFICATION_THRESHOLD", str(DEFAULT_CLARIFICATION_THRESHOLD)).strip()
    return float(raw) if raw else DEFAULT_CLARIFICATION_THRESHOLD


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Awaaz API", version="0.1.0", lifespan=lifespan)

# Allow the Vite frontend (and any origin configured via ALLOWED_ORIGINS) to call the API.
# Trailing slashes are stripped because browsers never send trailing slashes in Origin.
_allowed_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _validate_and_read_audio(filename: str, content_type: str | None) -> tuple[str, str]:
    suffix = Path(filename or "").suffix.lower()
    ctype = (content_type or "").split(";")[0].strip().lower()
    if suffix not in ALLOWED_EXTENSIONS and ctype not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type ({ctype or 'unknown'}). Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )
    if ctype and ctype not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported content type '{ctype}'.")
    return suffix or ".wav", ctype


def _build_clarifying_question(top_categories: list[str]) -> str:
    readable = [c.replace("_", " / ") for c in top_categories[:2]]
    if len(readable) == 2:
        options = f"{readable[0]} or {readable[1]}"
    elif readable:
        options = readable[0]
    else:
        options = "water, electricity, Wi-Fi, mess, or cleanliness"
    return (
        f"Could you clarify the main issue ({options}) "
        "and mention the building/hostel and floor if possible?"
    )


def _find_best_open_match(
    db: Session,
    embedding: list[float],
    category: str,
    location: Location,
) -> tuple[Ticket | None, float]:
    """Find the closest active ticket with matching category and non-conflicting location."""
    stmt = select(Ticket).where(
        Ticket.status.in_(ACTIVE_STATUSES),
        Ticket.category == category,
        Ticket.embedding.is_not(None),
    )
    candidates = db.scalars(stmt).all()

    best_ticket: Ticket | None = None
    best_score = -1.0
    for cand in candidates:
        cand_loc = Location(building=cand.building, floor=cand.floor, room=cand.room)
        if locations_conflict(location, cand_loc):
            continue
        score = cosine_similarity(embedding, cand.embedding or [])
        if score > best_score:
            best_score = score
            best_ticket = cand
    return best_ticket, round(best_score, 4) if best_ticket is not None else 0.0


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transcribe")
async def transcribe_endpoint(file: UploadFile = File(...)) -> dict[str, str | float]:
    """Transcribe an uploaded audio file (max 60s / 10 MB) without persisting it."""
    suffix, _ = _validate_and_read_audio(file.filename or "", file.content_type)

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
        result = transcribe_audio_bytes(data, suffix=suffix)
    except AudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "transcript": result.transcript,
        "language": result.language,
        "duration": result.duration,
    }


@app.post("/tickets", response_model=TicketSubmitResponse)
async def create_ticket(
    request: Request,
    db: Session = Depends(get_db),
    text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
):
    """Run the full complaint pipeline on JSON `{"text": "..."}` or multipart text/audio."""
    content_type = (request.headers.get("content-type") or "").lower()
    raw_text = text
    language = "unknown"

    if "application/json" in content_type:
        body = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="JSON body must be an object.")
        raw_text = body.get("text")
        if body.get("language"):
            language = str(body["language"])

    if file is not None:
        suffix, _ = _validate_and_read_audio(file.filename or "", file.content_type)
        data = await file.read(MAX_AUDIO_BYTES + 1)
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
        if len(data) > MAX_AUDIO_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Audio file exceeds maximum size of {MAX_AUDIO_BYTES // (1024 * 1024)} MB.",
            )
        try:
            stt_result = transcribe_audio_bytes(data, suffix=suffix)
        except AudioValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        raw_text = stt_result.transcript
        language = stt_result.language

    transcript = (raw_text or "").strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Provide non-empty text or an audio file.")

    # 1. Classify category + priority
    cls = classify_text(transcript)

    # 2. Low-confidence gate: ask one clarifying question instead of creating a ticket
    if cls.category_confidence < get_clarification_threshold():
        return JSONResponse(
            status_code=200,
            content=TicketSubmitResponse(
                action="needs_clarification",
                transcript=transcript,
                predicted_category=cls.category,
                category_confidence=cls.category_confidence,
                question=_build_clarifying_question(cls.top_categories),
                message="Confidence too low to auto-route. Please clarify before creating a ticket.",
            ).model_dump(mode="json"),
        )

    # 3. Extract campus location (gazetteer + regex + inferred 3-digit room floor)
    location = extract_location(transcript)

    # 4. Embed and check active open tickets for duplicates
    embedding = embed_text(transcript)
    best_match, best_score = _find_best_open_match(db, embedding, cls.category, location)

    if best_match is not None and best_score >= AUTO_MERGE_THRESHOLD:
        best_match.reporter_count += 1
        best_match.duplicate_score = best_score
        best_match.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(best_match)
        return JSONResponse(
            status_code=200,
            content=TicketSubmitResponse(
                action="merged",
                ticket=TicketOut.model_validate(best_match),
                similarity=best_score,
                message=f"Merged into existing open ticket #{best_match.id}.",
            ).model_dump(mode="json"),
        )

    possible_dup_id: int | None = None
    dup_score: float | None = None
    action = "created"
    message = "Ticket created."
    if best_match is not None and best_score >= POSSIBLE_DUP_THRESHOLD:
        possible_dup_id = best_match.id
        dup_score = best_score
        action = "created_possible_duplicate"
        message = f"Ticket created and flagged as possible duplicate of #{best_match.id}."

    ticket = Ticket(
        transcript=transcript,
        language=language,
        category=cls.category,
        priority=cls.priority,
        category_confidence=cls.category_confidence,
        priority_confidence=cls.priority_confidence,
        building=location.building,
        floor=location.floor,
        room=location.room,
        status="open",
        reporter_count=1,
        embedding=embedding,
        possible_duplicate_of=possible_dup_id,
        duplicate_score=dup_score,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return JSONResponse(
        status_code=201,
        content=TicketSubmitResponse(
            action=action,
            ticket=TicketOut.model_validate(ticket),
            similarity=dup_score,
            message=message,
        ).model_dump(mode="json"),
    )


@app.get("/tickets", response_model=list[TicketOut])
def list_tickets(
    db: Session = Depends(get_db),
    category: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    building: str | None = None,
    possible_duplicate: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Ticket]:
    """List tickets with optional admin filters, newest first."""
    stmt = select(Ticket)
    if category:
        stmt = stmt.where(Ticket.category == category)
    if priority:
        stmt = stmt.where(Ticket.priority == priority)
    if status:
        stmt = stmt.where(Ticket.status == status)
    if building:
        stmt = stmt.where(Ticket.building == building)
    if possible_duplicate is True:
        stmt = stmt.where(Ticket.possible_duplicate_of.is_not(None))
    elif possible_duplicate is False:
        stmt = stmt.where(Ticket.possible_duplicate_of.is_(None))
    stmt = stmt.order_by(desc(Ticket.created_at), desc(Ticket.id)).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int, db: Session = Depends(get_db)) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"Ticket #{ticket_id} not found.")
    return ticket


@app.patch("/tickets/{ticket_id}/status", response_model=TicketOut)
def update_ticket_status(
    ticket_id: int,
    payload: TicketStatusUpdate,
    db: Session = Depends(get_db),
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"Ticket #{ticket_id} not found.")
    ticket.status = payload.status
    ticket.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/stats/hotspots", response_model=HotspotStatsResponse)
def get_hotspot_stats(db: Session = Depends(get_db)) -> HotspotStatsResponse:
    """Aggregate ticket and reporter counts by building, category, and both."""
    tickets = db.scalars(select(Ticket)).all()

    by_bld_tickets: Counter[str] = Counter()
    by_bld_reports: Counter[str] = Counter()
    by_cat_tickets: Counter[str] = Counter()
    by_cat_reports: Counter[str] = Counter()
    by_pair_tickets: Counter[tuple[str, str]] = Counter()
    by_pair_reports: Counter[tuple[str, str]] = Counter()

    open_tickets = 0
    total_reports = 0
    for t in tickets:
        if t.status in ACTIVE_STATUSES:
            open_tickets += 1
        total_reports += t.reporter_count

        bld = t.building or "Unknown"
        by_bld_tickets[bld] += 1
        by_bld_reports[bld] += t.reporter_count
        by_cat_tickets[t.category] += 1
        by_cat_reports[t.category] += t.reporter_count
        by_pair_tickets[(bld, t.category)] += 1
        by_pair_reports[(bld, t.category)] += t.reporter_count

    return HotspotStatsResponse(
        total_tickets=len(tickets),
        open_tickets=open_tickets,
        total_reports=total_reports,
        by_building=[
            HotspotBucket(building=bld, ticket_count=cnt, reporter_count=by_bld_reports[bld])
            for bld, cnt in by_bld_tickets.most_common()
        ],
        by_category=[
            HotspotBucket(category=cat, ticket_count=cnt, reporter_count=by_cat_reports[cat])
            for cat, cnt in by_cat_tickets.most_common()
        ],
        by_building_category=[
            HotspotBucket(
                building=bld,
                category=cat,
                ticket_count=cnt,
                reporter_count=by_pair_reports[(bld, cat)],
            )
            for (bld, cat), cnt in by_pair_tickets.most_common()
        ],
    )
