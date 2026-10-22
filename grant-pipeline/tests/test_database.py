import pytest

from app.db.database import _normalize_database_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "postgres://user:password@db.example:5432/postgres",
            "postgresql+psycopg://user:password@db.example:5432/postgres",
        ),
        (
            "postgresql://user:password@db.example:5432/postgres",
            "postgresql+psycopg://user:password@db.example:5432/postgres",
        ),
        (
            "postgresql+psycopg://user:password@db.example:5432/postgres",
            "postgresql+psycopg://user:password@db.example:5432/postgres",
        ),
    ],
)
def test_normalize_postgres_url(url, expected):
    assert _normalize_database_url(url) == expected


def test_rejects_non_supabase_https_url_without_echoing_it():
    with pytest.raises(ValueError, match="PostgreSQL connection URI") as error:
        _normalize_database_url("https://project-ref.example.com")

    assert "project-ref" not in str(error.value)


def test_builds_ssl_postgres_url_from_supabase_project_url():
    url = _normalize_database_url(
        "https://project-ref.supabase.co",
        supabase_db_password="p@ss:/#word",
    )

    assert url.startswith("postgresql+psycopg://grants_app:")
    assert "@db.project-ref.supabase.co:5432/postgres?sslmode=require" in url
    assert "p%40ss%3A%2F%23word" in url


def test_requires_database_password_for_supabase_project_url():
    with pytest.raises(ValueError, match="SUPABASE_DB_PASSWORD"):
        _normalize_database_url("https://project-ref.supabase.co")
