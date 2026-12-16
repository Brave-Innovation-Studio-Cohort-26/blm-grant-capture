"""Start the Grant Finder Claude Managed Agent and turn its results into an import preview.

Flow:
1. ``start_run`` creates one agent session (agent + environment + vault) with a
   kickoff message, and records it in ``grants.grant_finder_runs``.
2. ``collect_runs`` checks every running session. When one is finished it reads
   the agent's final ``grant-finder-json`` block, validates each record with the
   same rules as a manual upload, and saves a ``grant_import_batches`` preview.
3. A contributor reviews that preview in the dashboard and confirms it. Nothing
   reaches ``grants.opportunities`` without that confirmation.

Site passwords never pass through this app: they live in the agent's vault on
the Claude Platform and are referenced only by vault ID.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings, require
from app.db.models import GrantFinderRun, GrantImportBatch
from app.extraction.grant_finder_validation import validate_grant_finder_record

logger = logging.getLogger(__name__)

RESULT_FENCE = "grant-finder-json"
CREATED_BY_PREFIX = "grant-finder-agent:"
MAX_RECORDS = 500
_RESULT_PATTERN = re.compile(r"```" + re.escape(RESULT_FENCE) + r"[ \t]*\n(.*?)\n```", re.DOTALL)

RESULT_FIELDS = (
    "title", "funder", "support_type", "program", "disposition", "disposition_reason",
    "next_action", "next_deadline", "full_proposal_deadline", "timing", "cycle",
    "proposed_use", "applicant_location", "project_location", "beneficiary_area",
    "applicant_route", "published_amount_min", "published_amount_max", "published_quantity",
    "historical_award", "suggested_ask", "required_step", "eligibility_and_restrictions",
    "official_url", "source_section", "evidence_text", "discovery_urls", "permitted_use",
    "lead_time", "frequency_limit", "fulfillment_terms", "event_date", "date_checked",
    "source_conflicts", "missing_fields", "requirements",
)


class GrantFinderNotConfigured(RuntimeError):
    """Raised when the agent, environment or vault ID is missing."""


def kickoff_message(today: date) -> str:
    fields = ", ".join(RESULT_FIELDS)
    return (
        f"Run this week's scan. Today is {today.isoformat()}.\n\n"
        "Scope for this run: Double the Donation only. Do not log in to, search or crawl "
        "GrantStation; GrantStation alerts are imported separately from email. In your "
        "coverage log, record GrantStation as out of scope for this run (not incomplete). "
        "You may still read public funder sites to verify Double the Donation leads.\n\n"
        "Otherwise follow your instructions as usual, including the Google Sheet.\n\n"
        "In addition, end your final message with exactly one fenced code block whose "
        f"info string is `{RESULT_FENCE}`, containing a JSON object of the form "
        '{"opportunities": [ ... ]}. Include every Cash Grant, In-Kind Donation and Pet '
        "Center Expansion row from the Sheet, one object per row, using these keys: "
        f"{fields}.\n\n"
        "Rules for that block:\n"
        "- support_type is one of cash_grant, in_kind_donation, sponsorship, other.\n"
        "- program is one of Brave Pets, Brayden's Books, Brave Friends Adventures, "
        "Organization-wide support, Pet Center Expansion.\n"
        "- disposition is one of Ready for review, Verify, Partner or invitation needed, "
        "Monitor, Exclude. timing is one of Urgent, Main window, Rolling, Monitor, Unknown.\n"
        "- Dates are YYYY-MM-DD; amounts are plain numbers; use null for anything unknown.\n"
        "- discovery_urls and missing_fields are lists of strings (empty when there is "
        "nothing to report).\n"
        '- requirements is a list of objects: {"description": "...", "evidence_text": "..."}. '
        "evidence_text is the funder's exact words for that requirement, or null.\n"
        '- source_conflicts is a list of objects: {"field": "...", "values": ["..."], '
        '"source_urls": ["https://..."]}, or an empty list.\n'
        "- evidence_text must be copied word for word from the funder page you read.\n"
        "- Never include usernames, passwords or any other credential in the block.\n"
        "If no opportunities qualified, return {\"opportunities\": []}."
    )


def budget_cents(usd: str) -> str:
    """The API takes amounts in minor units: "10" dollars becomes "1000" cents."""
    cents = int((Decimal(usd) * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if cents <= 0:
        raise ValueError("GRANT_FINDER_BUDGET_USD must be greater than zero")
    return str(cents)


def _client():
    import anthropic

    return anthropic.Anthropic(api_key=require("anthropic_api_key"))


def _config() -> tuple[str, str, str]:
    settings = get_settings()
    missing = [
        name.upper()
        for name in ("grant_finder_agent_id", "grant_finder_environment_id", "grant_finder_vault_id")
        if not getattr(settings, name)
    ]
    if missing:
        raise GrantFinderNotConfigured("Set " + ", ".join(missing) + " to run the Grant Finder agent")
    return (
        settings.grant_finder_agent_id,
        settings.grant_finder_environment_id,
        settings.grant_finder_vault_id,
    )


def start_run(
    session_factory: Callable[[], Session],
    *,
    client: Any = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Start one agent session unless a previous one is still running."""
    agent_id, environment_id, vault_id = _config()
    with session_factory() as db:
        running = db.scalar(
            select(GrantFinderRun).where(GrantFinderRun.status == "running").limit(1)
        )
        if running is not None:
            return {"status": "skipped", "reason": "a Grant Finder run is still in progress",
                    "session_id": running.session_id}

    today = today or datetime.now(timezone.utc).date()
    client = client or _client()
    session = client.beta.sessions.create(
        agent=agent_id,
        environment_id=environment_id,
        vault_ids=[vault_id],
        title=f"Weekly grant scan {today.isoformat()}",
        metadata={"source": "blm-grant-capture", "kind": "weekly-scan"},
        budget={
            "type": "limit",
            "max_list_cost": {"amount": budget_cents(get_settings().grant_finder_budget_usd), "currency": "USD"},
        },
        initial_events=[{
            "type": "user.message",
            "content": [{"type": "text", "text": kickoff_message(today)}],
        }],
    )
    with session_factory() as db:
        db.add(GrantFinderRun(session_id=session.id, status="running"))
        db.commit()
    logger.info("Started Grant Finder session %s", session.id)
    return {"status": "started", "session_id": session.id}


def _plain(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def _texts(value: Any) -> Iterable[str]:
    """Yield every text string found in an event's content blocks."""
    value = _plain(value)
    if isinstance(value, dict):
        if isinstance(value.get("text"), str):
            yield value["text"]
        for key, item in value.items():
            if key != "text":
                yield from _texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _texts(item)


def _events(client: Any, session_id: str) -> list[dict[str, Any]]:
    events = []
    page = client.beta.sessions.events.list(session_id, order="asc", limit=100)
    for event in page:  # the SDK page iterator follows the cursor
        events.append(_plain(event))
    return events


def extract_records(agent_text: str) -> list[dict[str, Any]] | None:
    """Return the records from the last result block, or None when there is none."""
    blocks = _RESULT_PATTERN.findall(agent_text)
    if not blocks:
        return None
    try:
        payload = json.loads(blocks[-1])
    except json.JSONDecodeError as error:
        raise ValueError(f"The agent's {RESULT_FENCE} block is not valid JSON: {error.msg}") from error
    records = payload.get("opportunities") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise ValueError(f"The agent's {RESULT_FENCE} block must hold a list of opportunity objects")
    if len(records) > MAX_RECORDS:
        raise ValueError(f"The agent returned {len(records)} records; the limit is {MAX_RECORDS}")
    return records


def _stop_reason(events: list[dict[str, Any]]) -> str | None:
    for event in reversed(events):
        if event.get("type") == "session.status_idle":
            reason = event.get("stop_reason") or {}
            return reason.get("type") if isinstance(reason, dict) else str(reason)
    return None


def _session_error(events: list[dict[str, Any]]) -> str | None:
    for event in reversed(events):
        if event.get("type") == "session.error":
            error = event.get("error") or {}
            return (error.get("message") if isinstance(error, dict) else None) or "the agent session reported an error"
    return None


def _finish(db: Session, run: GrantFinderRun, status: str, error: str | None = None) -> None:
    run.status = status
    run.last_error = error[:1000] if error else None
    run.finished_at = datetime.now(timezone.utc)


def _import_preview(db: Session, run: GrantFinderRun, records: list[dict[str, Any]], source_text: str) -> None:
    accepted, rejected = [], []
    for index, raw in enumerate(records, start=1):
        record, warnings = validate_grant_finder_record(raw, source_text=source_text)
        if record is None:
            rejected.append({"row": index, "warnings": warnings})
        else:
            accepted.append({"row": index, "record": record, "warnings": warnings})
    run.accepted_count, run.rejected_count = len(accepted), len(rejected)
    if not accepted:
        _finish(db, run, "no_records", "; ".join(
            f"row {item['row']}: {', '.join(item['warnings'])}" for item in rejected
        ) or None)
        return
    data = json.dumps({"session_id": run.session_id, "opportunities": records},
                      sort_keys=True, ensure_ascii=False).encode()
    batch = GrantImportBatch(
        filename=f"Grant Finder agent run {run.started_at.date().isoformat()} ({run.session_id}).json",
        content_type="application/json",
        file_sha256=hashlib.sha256(data).hexdigest(),
        source_file=data,
        status="preview",
        preview_records=[item["record"] for item in accepted],
        warnings=[{"row": item["row"], "warnings": item["warnings"]} for item in accepted] + rejected,
        created_by=CREATED_BY_PREFIX + run.session_id,
    )
    db.add(batch)
    db.flush()
    run.import_batch_id = batch.id
    _finish(db, run, "imported")


def collect_runs(
    session_factory: Callable[[], Session],
    *,
    client: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Turn every finished agent session into an import preview."""
    now = now or datetime.now(timezone.utc)
    max_age = timedelta(hours=get_settings().grant_finder_max_run_hours)
    with session_factory() as db:
        session_ids = list(db.scalars(
            select(GrantFinderRun.session_id).where(GrantFinderRun.status == "running")
        ))
    if not session_ids:
        return {"checked": 0, "results": []}

    client = client or _client()
    results = []
    for session_id in session_ids:
        outcome = _collect_one(session_factory, client, session_id, now, max_age)
        results.append({"session_id": session_id, "status": outcome})
    return {"checked": len(session_ids), "results": results}


def _collect_one(session_factory, client, session_id: str, now: datetime, max_age: timedelta) -> str:
    session = client.beta.sessions.retrieve(session_id)
    with session_factory() as db:
        run = db.scalar(
            select(GrantFinderRun).where(GrantFinderRun.session_id == session_id).with_for_update()
        )
        if run is None or run.status != "running":
            return run.status if run else "missing"
        if session.status in ("running", "rescheduling"):
            if now - run.started_at > max_age:
                _finish(db, run, "failed", f"the agent was still running after {max_age}; stopped waiting")
                db.commit()
                return "failed"
            return "running"

        events = _events(client, session_id)
        agent_text = "\n".join(
            text for event in events if event.get("type") == "agent.message"
            for text in _texts(event.get("content"))
        )
        # What the agent actually read (fetched pages, tool output) is the source
        # text that evidence quotes are checked against, as with manual uploads.
        source_text = "\n".join(
            text for event in events if event.get("type") in ("agent.tool_result", "agent.mcp_tool_result")
            for text in _texts(event.get("content"))
        )
        try:
            records = extract_records(agent_text)
        except ValueError as error:
            _finish(db, run, "failed", str(error))
            db.commit()
            return "failed"
        if records is None:
            reason = _session_error(events) or _stop_reason(events)
            detail = f" (session stopped: {reason})" if reason else ""
            _finish(db, run, "failed", f"the agent finished without a {RESULT_FENCE} block{detail}")
            db.commit()
            return "failed"
        _import_preview(db, run, records, source_text)
        db.commit()
        return run.status
