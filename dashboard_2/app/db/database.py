"""Small SQLAlchemy pools for Supabase serverless connections."""

from __future__ import annotations

from collections.abc import Generator
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

POSTGRESQL_SCHEME = "postgresql://"


def _normalize_database_url(database_url: str) -> str:
    """Require Supabase's transaction pooler and normalize the psycopg driver."""

    if database_url.startswith("postgres://"):
        database_url = POSTGRESQL_SCHEME + database_url.removeprefix("postgres://")
    normalized = database_url
    if normalized.startswith(POSTGRESQL_SCHEME):
        normalized = "postgresql+psycopg://" + normalized.removeprefix(POSTGRESQL_SCHEME)
    elif not normalized.startswith("postgresql+psycopg://"):
        raise ValueError("Database URL must be a Supabase transaction pooler URI.")

    parsed = urlsplit(normalized)
    if (
        not parsed.hostname
        or not parsed.hostname.endswith(".pooler.supabase.com")
        or parsed.port != 6543
        or not parsed.username
        or parsed.password is None
        or parse_qs(parsed.query).get("sslmode") != ["require"]
    ):
        raise ValueError(
            "Database URLs must use the SSL-enabled Supabase transaction pooler on port 6543."
        )
    return normalized


def _make_engine(database_url: str) -> Engine:
    return create_engine(
        _normalize_database_url(database_url),
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
        connect_args={"prepare_threshold": None},
    )


settings = get_settings()
api_engine = _make_engine(settings.api_database_url)
worker_engine = _make_engine(settings.worker_database_url)

SessionLocal = sessionmaker(bind=api_engine, autoflush=False, expire_on_commit=False)
WorkerSessionLocal = sessionmaker(bind=worker_engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield and close one read-API database session."""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
