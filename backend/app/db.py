"""SQLAlchemy database engine and session helper.

Uses DATABASE_URL from env (Postgres in docker-compose/Supabase/Neon/prod),
falling back to a local SQLite file (`sqlite:///./awaaz.db`) for zero-setup local dev.
"""

from __future__ import annotations

import os
from collections.abc import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Load repo-root or cwd .env before reading DATABASE_URL / ALLOWED_ORIGINS / etc.
load_dotenv()

DEFAULT_SQLITE_URL = "sqlite:///./awaaz.db"


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    """Normalize provider URLs (postgres://, postgresql://) for SQLAlchemy + psycopg 3."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def get_database_url() -> str:
    raw = os.getenv("DATABASE_URL", DEFAULT_SQLITE_URL).strip()
    return normalize_database_url(raw) if raw else DEFAULT_SQLITE_URL


def build_engine(database_url: str | None = None):
    url = normalize_database_url(database_url) if database_url else get_database_url()
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, future=True)
    # pool_pre_ping recovers cleanly after Neon/Supabase idle pauses/scale-to-zero.
    return create_engine(url, pool_pre_ping=True, future=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(target_engine=None) -> None:
    """Create tables if they do not exist yet."""
    from app import models  # noqa: F401 — ensures Ticket is registered on Base.metadata

    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
