import pytest

from app.db import database
from app.db.database import _normalize_database_url


def test_normalizes_supabase_transaction_pooler_uri() -> None:
    normalized = _normalize_database_url(
        "postgresql://grants_api:secret@aws-0-us-east-1.pooler.supabase.com:6543/"
        "postgres?sslmode=require"
    )
    assert normalized.startswith("postgresql+psycopg://")


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql://user:secret@db.example.com:5432/postgres",
        "postgresql://user:secret@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
        "https://project.supabase.co",
    ],
)
def test_rejects_non_transaction_pooler_url(database_url: str) -> None:
    with pytest.raises(ValueError, match="transaction pooler"):
        _normalize_database_url(database_url)


def test_api_and_worker_session_factories_are_independent(monkeypatch) -> None:
    database.get_api_session_factory.cache_clear()
    database.get_worker_session_factory.cache_clear()

    def api_setting(name: str) -> str:
        if name == "api_database_url":
            return (
                "postgresql://grants_api:api-password@aws-0-us-east-1.pooler.supabase.com:6543/"
                "postgres?sslmode=require"
            )
        raise AssertionError(f"unexpected setting requested: {name}")

    monkeypatch.setattr(database, "require", api_setting)
    api_factory = database.get_api_session_factory()

    def worker_setting(name: str) -> str:
        if name == "worker_database_url":
            return (
                "postgresql://grants_app:worker-password@aws-0-us-east-1.pooler.supabase.com:6543/"
                "postgres?sslmode=require"
            )
        raise AssertionError(f"unexpected setting requested: {name}")

    monkeypatch.setattr(database, "require", worker_setting)
    worker_factory = database.get_worker_session_factory()

    assert api_factory.kw["bind"] is not worker_factory.kw["bind"]
    assert api_factory.kw["bind"].url.username == "grants_api"
    assert worker_factory.kw["bind"].url.username == "grants_app"

    api_factory.kw["bind"].dispose()
    worker_factory.kw["bind"].dispose()
    database.get_api_session_factory.cache_clear()
    database.get_worker_session_factory.cache_clear()
