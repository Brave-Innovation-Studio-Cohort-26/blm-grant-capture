"""PostgreSQL engine and session lifecycle."""

from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def _normalize_database_url(database_url: str) -> str:
    """Use the psycopg 3 SQLAlchemy dialect for Railway URLs."""

    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL must be set before importing app.db.database")

engine = create_engine(
    _normalize_database_url(database_url),
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


# Creates a new session, use this at the endpoint level and pass in the session
# through to services which will then pass it into repositories
def get_db() -> Generator[Session, None, None]:
    """Yield a database session and close it after the request finishes."""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
