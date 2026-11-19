"""Create or remove clearly marked synthetic records in a local PostgreSQL database.

Never points at hosted Supabase: LOCAL_DEMO_DATABASE_URL must resolve to loopback.
"""
from __future__ import annotations

import argparse
from datetime import date
from urllib.parse import urlsplit

import psycopg

SYNTHETIC_SOURCE = "LOCAL DEMO — SYNTHETIC"
RECEIPT_MARKER = "LOCAL DEMO — SYNTHETIC — installment 1"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

OPPORTUNITIES = (
    {
        "key": "suspect",
        "title": "DEMO — Community Joy Grant",
        "funder": "Fictional Community Foundation",
        "deadline": date(2027, 3, 31),
        "award_amount": "5000.00",
        "status": "needs_review",
        "stage": 0,
        "outcome": "pending",
        "reviewed": False,
        "qualified": False,
        "program": "General/Other",
        "cycle": "2027",
        "timeline": None,
        "decision_process": None,
        "notes": "Fictional opportunity for local demonstration only.",
    },
    {
        "key": "qualified",
        "title": "DEMO — Children's Experience Fund",
        "funder": "Fictional Children's Fund",
        "deadline": date(2027, 4, 15),
        "award_amount": "12000.00",
        "status": "pending",
        "stage": 2,
        "outcome": "pending",
        "reviewed": True,
        "qualified": True,
        "program": "Brave Friends",
        "cycle": "2027",
        "timeline": "Spring 2027",
        "decision_process": "Fictional panel review",
        "notes": "Synthetic qualified prospect; not a real funding opportunity.",
    },
    {
        "key": "application",
        "title": "DEMO — Creative Moments Fund",
        "funder": "Fictional Arts & Joy Trust",
        "deadline": date(2027, 5, 1),
        "award_amount": "18000.00",
        "status": "in_progress",
        "stage": 3,
        "outcome": "pending",
        "reviewed": True,
        "qualified": True,
        "program": "Brave Pets",
        "cycle": "2027",
        "timeline": "Summer 2027",
        "decision_process": "Fictional rolling review",
        "notes": "Synthetic application-in-progress example.",
    },
    {
        "key": "lost",
        "title": "DEMO — Bright Futures Fund",
        "funder": "Fictional Bright Futures Trust",
        "deadline": date(2027, 2, 28),
        "award_amount": "8000.00",
        "status": "rejected",
        "stage": 4,
        "outcome": "lost",
        "reviewed": True,
        "qualified": True,
        "program": "General/Other",
        "cycle": "2027",
        "timeline": "Winter 2027",
        "decision_process": "Fictional committee review",
        "notes": "Synthetic unsuccessful prospect for pipeline demonstration.",
    },
    {
        "key": "awarded",
        "title": "DEMO — Family Support Initiative",
        "funder": "Fictional Family Support Fund",
        "deadline": date(2027, 1, 31),
        "award_amount": "25000.00",
        "status": "completed",
        "stage": 6,
        "outcome": "won",
        "reviewed": True,
        "qualified": True,
        "program": "Brave Friends",
        "cycle": "2027",
        "timeline": "Winter 2027",
        "decision_process": "Fictional board approval",
        "notes": "Synthetic awarded grant with a partial receipt.",
    },
)


def validate_local_database_url(database_url: str) -> str:
    """Reject every non-loopback target before opening a database connection."""
    parsed = urlsplit(database_url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError("LOCAL_DEMO_DATABASE_URL must be a PostgreSQL URL.")
    if parsed.hostname not in LOCAL_HOSTS:
        raise ValueError(
            "Refusing database host outside localhost/loopback. Hosted Supabase is never allowed."
        )
    if not parsed.path or parsed.path == "/":
        raise ValueError("LOCAL_DEMO_DATABASE_URL must include a database name.")
    return database_url


def _require_schema(connection: psycopg.Connection) -> None:
    required = (
        "grants.opportunities",
        "grants.grant_applications",
        "grants.grant_receipts",
    )
    missing = [
        name for name in required
        if connection.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0] is None
    ]
    if missing:
        raise RuntimeError(
            "Local database is not migrated. Apply schema.sql and all numbered migrations first: "
            + ", ".join(missing)
        )


def _upsert_opportunity(connection: psycopg.Connection, item: dict) -> int:
    existing = connection.execute(
        """
        SELECT opportunity_id FROM grants.opportunities
        WHERE title = %s AND source = %s
        """,
        (item["title"], SYNTHETIC_SOURCE),
    ).fetchall()
    if len(existing) > 1:
        raise RuntimeError(f"Multiple synthetic rows found for {item['title']!r}; reset first.")
    values = (
        item["funder"], item["deadline"], item["award_amount"], item["status"],
        item["stage"], item["outcome"], item["reviewed"], item["qualified"],
        item["program"], item["cycle"], item["timeline"], item["decision_process"],
        item["notes"],
    )
    if existing:
        opportunity_id = existing[0][0]
        connection.execute(
            """
            UPDATE grants.opportunities SET
                funder=%s, deadline=%s, award_amount=%s, status=%s, stage=%s,
                outcome=%s, reviewed=%s, qualified=%s, program=%s, cycle=%s,
                timeline=%s, decision_process=%s, notes=%s, updated_at=now(),
                version=version+1
            WHERE opportunity_id=%s AND source=%s
            """,
            (*values, opportunity_id, SYNTHETIC_SOURCE),
        )
        return opportunity_id

    return connection.execute(
        """
        INSERT INTO grants.opportunities
            (title, funder, deadline, award_amount, status, stage, outcome,
             reviewed, qualified, program, cycle, timeline, decision_process,
             notes, source)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING opportunity_id
        """,
        (item["title"], *values, SYNTHETIC_SOURCE),
    ).fetchone()[0]


def _upsert_application(
    connection: psycopg.Connection,
    opportunity_id: int,
    *,
    cycle: int,
    draft_status: str,
    outcome: str,
    requested_amount: str,
    awarded_amount: str | None = None,
    submitted_at: date | None = None,
    decision_at: date | None = None,
) -> int:
    existing = connection.execute(
        """
        SELECT id, created_by FROM grants.grant_applications
        WHERE opportunity_id=%s AND application_cycle=%s
        """,
        (opportunity_id, cycle),
    ).fetchone()
    values = (draft_status, outcome, requested_amount, awarded_amount, submitted_at, decision_at)
    if existing:
        application_id, created_by = existing
        if created_by is not None:
            raise RuntimeError(
                "A non-synthetic application already uses a demo opportunity/cycle; "
                "refusing to overwrite it."
            )
        connection.execute(
            """
            UPDATE grants.grant_applications SET
                draft_status=%s, outcome=%s, requested_amount=%s, awarded_amount=%s,
                submitted_at=%s, decision_at=%s, updated_at=now()
            WHERE id=%s AND created_by IS NULL
            """,
            (*values, application_id),
        )
        return application_id

    return connection.execute(
        """
        INSERT INTO grants.grant_applications
            (opportunity_id, application_cycle, draft_status, outcome,
             requested_amount, awarded_amount, submitted_at, decision_at, created_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL)
        RETURNING id
        """,
        (opportunity_id, cycle, *values),
    ).fetchone()[0]


def seed(connection: psycopg.Connection) -> dict[str, int]:
    _require_schema(connection)
    ids = {item["key"]: _upsert_opportunity(connection, item) for item in OPPORTUNITIES}

    _upsert_application(
        connection, ids["application"], cycle=2027, draft_status="internal_review",
        outcome="pending", requested_amount="15000.00",
    )
    awarded_application_id = _upsert_application(
        connection, ids["awarded"], cycle=2027, draft_status="submitted",
        outcome="approved", requested_amount="25000.00", awarded_amount="25000.00",
        submitted_at=date(2026, 10, 15), decision_at=date(2026, 11, 1),
    )
    receipt = connection.execute(
        "SELECT id FROM grants.grant_receipts WHERE application_id=%s AND note=%s",
        (awarded_application_id, RECEIPT_MARKER),
    ).fetchone()
    if receipt:
        connection.execute(
            "UPDATE grants.grant_receipts SET amount=%s, received_on=%s WHERE id=%s",
            ("5000.00", date(2026, 11, 10), receipt[0]),
        )
    else:
        connection.execute(
            """
            INSERT INTO grants.grant_receipts (application_id, amount, received_on, note)
            VALUES (%s, %s, %s, %s)
            """,
            (awarded_application_id, "5000.00", date(2026, 11, 10), RECEIPT_MARKER),
        )
    return {"opportunities": len(ids), "applications": 2, "receipts": 1}


def reset(connection: psycopg.Connection) -> int:
    _require_schema(connection)
    deleted = connection.execute(
        "DELETE FROM grants.opportunities WHERE source=%s",
        (SYNTHETIC_SOURCE,),
    )
    return deleted.rowcount


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--seed", action="store_true", help="Create/update the deterministic local dataset.")
    actions.add_argument("--reset", action="store_true", help="Delete only synthetic-tagged opportunities and cascaded records.")
    parser.add_argument(
        "--confirm-local-demo-reset", action="store_true",
        help="Required with --reset; confirms deletion of synthetic-tagged local demo records.",
    )
    args = parser.parse_args()
    if args.reset and not args.confirm_local_demo_reset:
        parser.error("--reset requires --confirm-local-demo-reset.")

    import os

    raw_url = os.environ.get("LOCAL_DEMO_DATABASE_URL")
    if not raw_url:
        parser.error("Set LOCAL_DEMO_DATABASE_URL to a disposable localhost PostgreSQL database.")
    database_url = validate_local_database_url(raw_url)

    with psycopg.connect(database_url) as connection:
        if args.seed:
            result = seed(connection)
            print(
                f"Seeded local synthetic dataset: {result['opportunities']} opportunities, "
                f"{result['applications']} applications, {result['receipts']} receipt."
            )
        else:
            print(f"Removed {reset(connection)} synthetic opportunities (and dependent rows).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
