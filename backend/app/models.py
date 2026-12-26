"""SQLAlchemy ORM model for campus complaint tickets.

Privacy invariant: NO raw audio is ever stored here — only the transcript and
embedding vector.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transcript: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)

    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    category_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    priority_confidence: Mapped[float] = mapped_column(Float, nullable=False)

    building: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    floor: Mapped[str | None] = mapped_column(String(20), nullable=True)
    room: Mapped[str | None] = mapped_column(String(50), nullable=True)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    reporter_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # JSON float list works on both SQLite (local dev) and Postgres (no pgvector needed for MVP).
    embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)

    # Set when similarity is in the review band (0.60 <= score < 0.80) with compatible location.
    possible_duplicate_of: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True
    )
    duplicate_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
