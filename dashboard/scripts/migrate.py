"""Apply pending SQL migrations before a production deployment goes live.

Vercel runs this as the build command (`[tool.vercel.scripts]` in
pyproject.toml). If a migration fails, the build fails and the version that is
already live keeps serving traffic.

    python scripts/migrate.py            # apply pending migrations
    python scripts/migrate.py --status   # list pending migrations, change nothing

MIGRATION_DATABASE_URL must be the database owner connection. Set it for
Vercel's Production environment only, so preview builds can never reach it.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "supabase" / "migrations"
LOCK_ID = 68219372

# Already applied to production by hand before this script existed. They are
# recorded on the first run, not executed again. Never add new files here.
BASELINE = (
    "20261110_pipeline.sql",
    "20261111_grant_lifecycle_reporting.sql",
    "20261113_ingestion_retry_policy.sql",
    "20261117_audit_history.sql",
    "20261118_application_integrity.sql",
    "20261125_function_search_path.sql",
    "20261125_grant_finder_imports.sql",
    "20261130_auth_role_hardening.sql",
    "20261210_grant_finder_agent_runs.sql",
    "20261211_application_workspace.sql",
)

# One object from each later baseline file, to prove the baseline is really there.
BASELINE_CHECK = """
SELECT to_regclass('grants.audit_events') IS NOT NULL
   AND to_regclass('grants.grant_import_batches') IS NOT NULL
   AND to_regclass('grants.grant_finder_runs') IS NOT NULL
   AND to_regclass('grants.application_reviews') IS NOT NULL
   AND to_regprocedure('grants.prevent_last_admin_removal()') IS NOT NULL
   AND EXISTS (
       SELECT 1 FROM information_schema.columns
       WHERE table_schema = 'grants' AND table_name = 'grant_applications'
         AND column_name = 'portal_url')
"""

# Files may carry their own BEGIN;/COMMIT;. Those lines are removed so each
# migration and its history row commit together. PL/pgSQL blocks use BEGIN
# without a semicolon and are not affected.
TRANSACTION_LINE = re.compile(r"^[ \t]*(BEGIN|COMMIT)[ \t]*;[ \t]*$", re.IGNORECASE | re.MULTILINE)


class MigrationError(RuntimeError):
    """A problem a person has to resolve before deploying."""


def _checksum(path: Path) -> str:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(text.encode()).hexdigest()


def _record(connection: psycopg.Connection, path: Path) -> None:
    connection.execute(
        "INSERT INTO grants.schema_migrations (filename, checksum) VALUES (%s, %s)",
        (path.name, _checksum(path)),
    )


def _history(connection: psycopg.Connection) -> dict[str, str] | None:
    """Applied filename -> checksum, or None when no history table exists yet."""
    if connection.execute("SELECT to_regclass('grants.schema_migrations')").fetchone()[0] is None:
        return None
    return dict(connection.execute("SELECT filename, checksum FROM grants.schema_migrations").fetchall())


def _pending(files: list[Path], applied: dict[str, str]) -> list[Path]:
    for path in files:
        if path.name in applied and applied[path.name] != _checksum(path):
            raise MigrationError(
                f"{path.name} was edited after it was applied. "
                "Restore it and put the change in a new migration file."
            )
    return [path for path in files if path.name not in applied]


def _require_baseline(connection: psycopg.Connection) -> None:
    if not connection.execute(BASELINE_CHECK).fetchone()[0]:
        raise MigrationError(
            "This database is missing schema.sql or some of the baseline migrations. "
            f"Apply them by hand through {BASELINE[-1]}, then run this again."
        )


def migrate(database_url: str, directory: Path = MIGRATIONS_DIR, *, status_only: bool = False) -> list[str]:
    """Apply pending migrations in filename order and return their names.

    Everything runs in one transaction, so a failure leaves the database
    exactly as it was. Transaction-scoped settings keep this safe through the
    Supabase transaction pooler.
    """
    files = sorted(directory.glob("*.sql"))
    baseline = [path for path in files if path.name in BASELINE]

    with psycopg.connect(database_url, prepare_threshold=None, connect_timeout=15) as connection:
        if status_only:
            connection.read_only = True
        else:
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
            # Fail the build rather than block the live app behind a long lock wait.
            connection.execute("SET LOCAL lock_timeout = '15s'")

        applied = _history(connection)
        if applied is None:
            _require_baseline(connection)
            applied = {path.name: _checksum(path) for path in baseline}
            if not status_only:
                connection.execute(
                    """
                    CREATE TABLE grants.schema_migrations (
                        filename text PRIMARY KEY,
                        checksum text NOT NULL,
                        applied_at timestamptz NOT NULL DEFAULT now()
                    )
                    """
                )
                connection.execute("ALTER TABLE grants.schema_migrations ENABLE ROW LEVEL SECURITY")
                connection.execute("REVOKE ALL ON grants.schema_migrations FROM PUBLIC, grants_app, grants_api")
                for path in baseline:
                    _record(connection, path)

        pending = _pending(files, applied)
        if not status_only:
            for path in pending:
                print(f"Applying {path.name}", flush=True)
                sql = TRANSACTION_LINE.sub("", path.read_text(encoding="utf-8"))
                try:
                    connection.execute(sql, prepare=False)
                except psycopg.Error as error:
                    raise MigrationError(f"{path.name} failed, nothing was changed: {error}") from error
                _record(connection, path)
    return [path.name for path in pending]


def main() -> int:
    status_only = "--status" in sys.argv[1:]
    environment = os.environ.get("VERCEL_ENV")
    if environment and environment != "production":
        print(f"Skipping database migrations for a {environment} build.")
        return 0

    database_url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not database_url:
        print(
            "WARNING: MIGRATION_DATABASE_URL is not set, so database migrations were NOT applied. "
            "See docs/deployment.md.",
            file=sys.stderr,
        )
        return 0

    try:
        names = migrate(database_url, status_only=status_only)
    except (MigrationError, psycopg.Error) as error:
        print(f"ERROR: database migration stopped this deployment. {error}", file=sys.stderr)
        return 1

    verb = "Pending" if status_only else "Applied"
    print(f"{verb}: {', '.join(names)}" if names else "Database is up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
