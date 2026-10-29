"""PostgreSQL engine and session lifecycle."""

from __future__ import annotations

from collections.abc import Generator
from urllib.parse import urlsplit

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _normalize_database_url(
    database_url: str,
    *,
    supabase_db_password: str | None = None,
    supabase_db_user: str = "grants_app",
) -> str:
    """Normalize PostgreSQL URLs or build a direct Supabase database URL."""

    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    if database_url.startswith("postgresql+psycopg://"):
        return database_url
    if database_url.startswith("https://"):
        parsed = urlsplit(database_url)
        hostname = parsed.hostname or ""
        suffix = ".supabase.co"
        if (
            not hostname.endswith(suffix)
            or hostname.count(".") != suffix.count(".")
            or parsed.username
            or parsed.password
            or parsed.port
        ):
            raise ValueError(
                "DATABASE_URL must be a Supabase project URL or PostgreSQL connection URI."
            )
        if not supabase_db_password:
            raise ValueError(
                "SUPABASE_DB_PASSWORD must be set when DATABASE_URL is a Supabase project URL."
            )
        project_ref = hostname.removesuffix(suffix)
        return URL.create(
            drivername="postgresql+psycopg",
            username=supabase_db_user,
            password=supabase_db_password,
            host=f"db.{project_ref}{suffix}",
            port=5432,
            database="postgres",
            query={"sslmode": "require"},
        ).render_as_string(hide_password=False)
    raise ValueError(
        "DATABASE_URL must be a PostgreSQL connection URI "
        "(postgresql:// or postgresql+psycopg://) or Supabase project URL."
    )


_settings = get_settings()
engine = create_engine(
    _normalize_database_url(
        _settings.database_url,
        supabase_db_password=_settings.supabase_db_password,
        supabase_db_user=_settings.supabase_db_user,
    ),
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
