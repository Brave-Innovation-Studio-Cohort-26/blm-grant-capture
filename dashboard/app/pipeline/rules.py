"""Nine-stage pipeline rules.

Pure functions: no database and no web framework, so every gate can be tested
alone. The API applies these rules; the database CHECK constraints repeat the
important ones as a last line of defense.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

STAGES = (
    "New Suspects",
    "Prospects",
    "Qualified",
    "LOI and/or Application",
    "Final Presentation",
    "Award Notification — Close Win/Loss",
    "Grant Setup",
    "Grant Activation",
    "Stewardship & Reporting",
)
PROGRAMS = ("Brave Friends", "Brave Pets", "Brayden’s Books", "General/Other")
OUTCOMES = ("pending", "won", "lost")
LAST_STAGE = len(STAGES) - 1
AWARD_STAGE = 5
ROLES = ("viewer", "contributor", "grant_writer", "admin")
DEFAULT_ROLE = "viewer"  # signed in, but no row in grants.user_roles
_RANK = {name: i for i, name in enumerate(ROLES)}
_LABEL = {"contributor": "a contributor", "grant_writer": "a grant writer", "admin": "an admin"}
MAX_AMOUNT = Decimal("100000000000")


class GateError(Exception):
    """A rule was not met. `code` maps to an HTTP status in the API layer."""

    def __init__(self, code: str, message: str, fields: list[str] | tuple[str, ...] = ()):
        super().__init__(message)
        self.code = code
        self.message = message
        self.fields = list(fields)


def is_open(stage: int, outcome: str) -> bool:
    """Open pipeline: stages 0-4 plus pending grants at Award Notification."""
    return stage < AWARD_STAGE or (stage == AWARD_STAGE and outcome == "pending")


def status_for(stage: int, outcome: str) -> str:
    """Keep the legacy `status` column meaningful for the existing views."""
    if outcome == "lost":
        return "rejected"
    if stage == 0:
        return "needs_review"
    if stage <= 2:
        return "pending"
    if stage <= AWARD_STAGE and outcome == "pending":
        return "in_progress"
    return "approved" if stage == AWARD_STAGE else "completed"


def effective_role(role: str | None) -> str:
    return role if role in _RANK else DEFAULT_ROLE


def has_role(role: str | None, minimum: str) -> bool:
    return _RANK[effective_role(role)] >= _RANK[minimum]


def require(role: str | None, minimum: str, action: str) -> None:
    """Raise GateError("forbidden") unless `role` is at least `minimum`."""
    if not has_role(role, minimum):
        mine = effective_role(role).replace("_", " ")
        raise GateError("forbidden", f"Only {_LABEL[minimum]} can {action}. Your role is {mine}.")


def _need_role(role: str | None, action: str) -> None:
    require(role, "grant_writer", action)


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def parse_amount(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation as error:
        raise GateError("invalid", "Enter the amount as a number.", ["award_amount"]) from error
    if not amount.is_finite() or amount < 0 or amount > MAX_AMOUNT:
        raise GateError("invalid", "Enter an amount between 0 and 100 billion.", ["award_amount"])
    return amount.quantize(Decimal("0.01"))


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as error:
        raise GateError("invalid", "Use a real date (YYYY-MM-DD).", ["deadline"]) from error


def plan_transition(
    grant: Mapping[str, Any], to_stage: int, payload: Mapping[str, Any], role: str | None
) -> dict[str, Any]:
    """Return the column updates for moving `grant` forward, or raise GateError."""
    stage, outcome = grant["stage"], grant["outcome"]
    if outcome == "lost":
        raise GateError("gate_not_met", "Lost grants cannot move forward.")
    if stage >= LAST_STAGE:
        raise GateError("gate_not_met", "Stewardship & Reporting is the final stage.")
    if to_stage != stage + 1:
        raise GateError("gate_not_met", "Grants move forward one stage at a time.")

    if stage == 0:
        _need_role(role, "confirm that an opportunity fits")
        if payload.get("confirm_fit") is not True:
            raise GateError(
                "gate_not_met",
                "A person must confirm the opportunity has been evaluated for fit.",
                ["confirm_fit"],
            )
        return {"stage": 1, "reviewed": True}

    if stage == 1:
        _need_role(role, "qualify an opportunity")
        timeline = _text(payload.get("timeline", grant.get("timeline")))
        process = _text(payload.get("decision_process", grant.get("decision_process")))
        amount = parse_amount(payload.get("award_amount", grant.get("award_amount")))
        deadline = parse_date(payload.get("deadline", grant.get("deadline")))
        missing = [
            name
            for name, present in (
                ("timeline", bool(timeline)),
                ("decision_process", bool(process)),
                ("award_amount", amount is not None),
                ("deadline", deadline is not None),
                ("confirmed", payload.get("confirmed") is True),
            )
            if not present
        ]
        if missing:
            raise GateError(
                "gate_not_met",
                "Provide the timeline or cycle, amount, application due date, and decision "
                "process, and confirm they were verified.",
                missing,
            )
        return {
            "stage": 2,
            "qualified": True,
            "timeline": timeline,
            "decision_process": process,
            "award_amount": amount,
            "deadline": deadline,
        }

    require(role, "contributor", "move a grant forward")
    if stage == AWARD_STAGE and outcome != "won":
        raise GateError("gate_not_met", "Record a won award before Grant Setup.", ["outcome"])
    return {"stage": to_stage}


def plan_award(grant: Mapping[str, Any], outcome: str, role: str | None) -> dict[str, Any]:
    _need_role(role, "record an award decision")
    if grant["stage"] != AWARD_STAGE:
        raise GateError("gate_not_met", "Award decisions are recorded at Award Notification.")
    if outcome not in ("won", "lost"):
        raise GateError("invalid", "Choose won or lost.", ["outcome"])
    return {"outcome": outcome}


def plan_new(payload: Mapping[str, Any], today: date) -> dict[str, Any]:
    """Validate a single manually entered opportunity (always New Suspects)."""
    title = _text(payload.get("title"))
    if not title:
        raise GateError("invalid", "Enter a grant title.", ["title"])
    program = payload.get("program") or "General/Other"
    if program not in PROGRAMS:
        raise GateError("invalid", "Choose a listed program.", ["program"])
    cycle = _text(payload.get("cycle")) or None
    if cycle and not (len(cycle) == 4 and cycle.isdigit()):
        raise GateError("invalid", "Use a four-digit cycle year.", ["cycle"])
    deadline = parse_date(payload.get("deadline"))
    return {
        "title": title[:200],
        "funder": _text(payload.get("funder"))[:200] or None,
        "program": program,
        "cycle": cycle,
        "deadline": deadline,
        "award_amount": parse_amount(payload.get("award_amount")),
        "notes": _text(payload.get("notes"))[:3000] or None,
        "stage": 0,
        "status": "expired" if deadline and deadline < today else "needs_review",
        "source": "Manual entry",
    }


def plan_details(grant: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate edits to a grant's details without bypassing a gate already passed."""
    updates: dict[str, Any] = {}
    for key in ("title", "funder", "notes", "timeline", "decision_process"):
        if key in payload:
            updates[key] = _text(payload[key]) or None
    if "program" in payload:
        if payload["program"] not in PROGRAMS:
            raise GateError("invalid", "Choose a listed program.", ["program"])
        updates["program"] = payload["program"]
    if "cycle" in payload:
        cycle = _text(payload["cycle"]) or None
        if cycle and not (len(cycle) == 4 and cycle.isdigit()):
            raise GateError("invalid", "Use a four-digit cycle year.", ["cycle"])
        updates["cycle"] = cycle
    if "deadline" in payload:
        updates["deadline"] = parse_date(payload["deadline"])
    if "award_amount" in payload:
        updates["award_amount"] = parse_amount(payload["award_amount"])
    if "title" in updates and not updates["title"]:
        raise GateError("invalid", "A grant needs a title.", ["title"])
    if grant["stage"] >= 2:
        required = ("deadline", "award_amount", "timeline", "decision_process")
        blanked = [k for k in required if k in updates and updates[k] is None]
        if blanked:
            raise GateError(
                "gate_not_met", "A qualified grant must keep its qualification details.", blanked
            )
    return updates
