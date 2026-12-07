"""Convert a workspace backup from the original browser-only dashboard.

Pure functions. Old grants that would break a stage gate are reported as
rejected instead of being inserted, and leftover sample records are dropped.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from app.pipeline import rules

MAX_GRANTS = 25_000
LEGACY_PROGRAMS = {
    "Books": "Brayden’s Books",
    "Pets": "Brave Pets",
    "Friends": "Brave Friends",
    "General/Other": "General/Other",
}


def _convert_grant(old: Mapping[str, Any]) -> dict[str, Any]:
    """Return Opportunity fields for one old grant or raise GateError(reason)."""
    name = str(old.get("name") or "").strip()
    if not name:
        raise rules.GateError("invalid", "Missing grant name.")
    program = LEGACY_PROGRAMS.get(old.get("program"))
    if program is None:
        raise rules.GateError("invalid", "Unknown program.")
    stage, outcome = old.get("stage"), old.get("outcome", "pending")
    if not isinstance(stage, int) or isinstance(stage, bool) or not 0 <= stage <= rules.LAST_STAGE:
        raise rules.GateError("invalid", "Stage must be 0 to 8.")
    if outcome not in rules.OUTCOMES:
        raise rules.GateError("invalid", "Unknown outcome.")
    reviewed, qualified = old.get("reviewed") is True, old.get("qualified") is True
    amount = rules.parse_amount(old.get("amount"))
    deadline = rules.parse_date(old.get("deadline") or None)
    timeline = str(old.get("timeline") or "").strip() or None
    process = str(old.get("decisionProcess") or "").strip() or None
    cycle = str(old.get("cycle") or "").strip() or None
    if cycle and not (len(cycle) == 4 and cycle.isdigit()):
        raise rules.GateError("invalid", "Cycle must be a four-digit year.")
    if stage >= 1 and not reviewed:
        raise rules.GateError("gate_not_met", "Past New Suspects without a recorded review.")
    if stage >= 2 and not (qualified and deadline and amount is not None and timeline and process):
        raise rules.GateError("gate_not_met", "Qualified without all four details confirmed.")
    if stage >= 6 and outcome != "won":
        raise rules.GateError("gate_not_met", "Past Award Notification without a won award.")
    return {
        "title": name[:200],
        "funder": (str(old.get("funder") or "").strip()[:200] or None),
        "program": program,
        "award_amount": amount,
        "deadline": deadline,
        "stage": stage,
        "outcome": outcome,
        "reviewed": reviewed,
        "qualified": qualified,
        "timeline": timeline,
        "decision_process": process,
        "cycle": cycle,
        "notes": (str(old.get("notes") or "").strip()[:3000] or None),
        "source": "Legacy backup",
        "status": rules.status_for(stage, outcome),
    }


def convert_backup(backup: Mapping[str, Any]) -> dict[str, Any]:
    if backup.get("version") != 1 or not isinstance(backup.get("grants"), list):
        raise rules.GateError("invalid", "This is not a supported workspace backup.")
    if len(backup["grants"]) > MAX_GRANTS:
        raise rules.GateError("invalid", f"A backup can hold at most {MAX_GRANTS:,} grants.")
    grants: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    kept: set[str] = set()
    for old in backup["grants"]:
        if not isinstance(old, Mapping):
            rejected.append({"legacy_id": "?", "name": "?", "reason": "Not a grant record."})
            continue
        legacy_id = str(old.get("id") or "")
        if legacy_id.startswith("sample-"):
            continue
        try:
            grants.append({**_convert_grant(old), "legacy_id": legacy_id})
            kept.add(legacy_id)
        except rules.GateError as error:
            rejected.append({"legacy_id": legacy_id, "name": str(old.get("name") or ""), "reason": error.message})
    tasks: list[dict[str, Any]] = []
    skipped = 0
    for old in backup.get("tasks") or []:
        try:
            title, due = str(old.get("title") or "").strip(), rules.parse_date(old.get("due"))
        except (rules.GateError, AttributeError):
            skipped += 1
            continue
        link = old.get("grantId") or None
        if not title or due is None or (link is not None and link not in kept):
            skipped += 1
            continue
        tasks.append({"title": title[:200], "due": due, "done": old.get("done") is True, "legacy_grant_id": link})
    return {"grants": grants, "tasks": tasks, "rejected": rejected, "tasks_skipped": skipped}
