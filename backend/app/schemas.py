"""Pydantic schemas for ticket creation, listing, updates, and hotspot stats."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

TicketStatus = Literal["open", "in_progress", "resolved", "closed"]
TicketAction = Literal["created", "merged", "created_possible_duplicate", "needs_clarification"]


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transcript: str
    language: str | None = None
    category: str
    priority: str
    category_confidence: float
    priority_confidence: float
    building: str | None = None
    floor: str | None = None
    room: str | None = None
    status: str
    reporter_count: int
    possible_duplicate_of: int | None = None
    duplicate_score: float | None = None
    created_at: datetime
    updated_at: datetime


class TicketSubmitResponse(BaseModel):
    action: TicketAction
    ticket: TicketOut | None = None
    similarity: float | None = None
    message: str | None = None
    # Populated only when action == "needs_clarification"
    transcript: str | None = None
    predicted_category: str | None = None
    category_confidence: float | None = None
    question: str | None = None


class TicketStatusUpdate(BaseModel):
    status: TicketStatus


class HotspotBucket(BaseModel):
    building: str | None = None
    category: str | None = None
    ticket_count: int
    reporter_count: int


class HotspotStatsResponse(BaseModel):
    total_tickets: int
    open_tickets: int
    total_reports: int
    by_building: list[HotspotBucket]
    by_category: list[HotspotBucket]
    by_building_category: list[HotspotBucket]
