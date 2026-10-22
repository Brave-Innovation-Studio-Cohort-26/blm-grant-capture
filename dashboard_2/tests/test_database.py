import pytest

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
