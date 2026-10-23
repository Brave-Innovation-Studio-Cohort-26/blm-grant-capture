"""Small SQLAlchemy pools for Supabase serverless connections."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import require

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


@lru_cache
def get_api_session_factory() -> sessionmaker[Session]:
    return sessionmaker(
        bind=_make_engine(require("api_database_url")),
        autoflush=False,
        expire_on_commit=False,
    )


@lru_cache
def get_worker_session_factory() -> sessionmaker[Session]:
    return sessionmaker(
        bind=_make_engine(require("worker_database_url")),
        autoflush=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Yield and close one read-API database session."""

    db = get_api_session_factory()()
    try:
        yield db
    finally:
        db.close()
