"""Portfolio reporting endpoints and spreadsheet-safe CSV export."""

from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.applications import _read_items
from app.api.auth import AuthenticatedUser
from app.db.database import get_db

router = APIRouter(prefix="/reports", tags=["reports"])
_FIELDS = (
    "application_cycle", "title", "funder", "program", "draft_status", "outcome",
    "submitted_at", "decision_at", "requested_amount", "awarded_amount",
    "received_total", "outstanding_amount",
)
_HEADER = (
    "Application cycle", "Grant", "Funder", "Program", "Draft status", "Outcome",
    "Submitted date", "Decision date", "Requested amount USD", "Awarded amount USD",
    "Received amount USD", "Outstanding amount USD",
)


def _report_items(
    db: Session, cycle: int | None, start_date: date | None, end_date: date | None
) -> tuple[int, list[dict]]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must be on or before end_date.")
    return _read_items(db, cycle=cycle, start_date=start_date, end_date=end_date)


def _summary(items: list[dict]) -> dict:
    submitted = [item for item in items if item["submitted_at"] is not None]
    denied = [item for item in items if item["outcome"] == "denied"]
    approved = [item for item in items if item["outcome"] == "approved"]
    awarded = sum((item["awarded_amount"] or Decimal(0) for item in approved), Decimal(0))
    received = sum((item["received_total"] or Decimal(0) for item in approved), Decimal(0))
    outstanding = sum((item["outstanding_amount"] or Decimal(0) for item in approved), Decimal(0))
    potential = sum(
        (item["requested_amount"] or Decimal(0) for item in items if item["outcome"] == "pending"),
        Decimal(0),
    )

    def grouped(key: str) -> list[dict]:
        groups: dict[str, dict] = {}
        for item in items:
            name = str(item[key] if item[key] is not None else "Unknown")
            group = groups.setdefault(name, {"value": name, "applications": 0, "denied": 0,
                                             "approved": 0, "awarded": Decimal(0),
                                             "requested_pending": Decimal(0),
                                             "received": Decimal(0), "outstanding": Decimal(0)})
            group["applications"] += 1
            group["denied"] += int(item["outcome"] == "denied")
            group["approved"] += int(item["outcome"] == "approved")
            if item["outcome"] == "pending":
                group["requested_pending"] += item["requested_amount"] or Decimal(0)
            if item["outcome"] == "approved":
                group["awarded"] += item["awarded_amount"] or Decimal(0)
                group["received"] += item["received_total"] or Decimal(0)
                group["outstanding"] += item["outstanding_amount"] or Decimal(0)
        return list(groups.values())

    return {
        "application_count": len(items),
        "submitted_count": len(submitted),
        "denied_count": len(denied),
        "approved_count": len(approved),
        "awarded_total": awarded,
        "received_total": received,
        "outstanding_total": outstanding,
        "potential_requested_total": potential,
        "by_cycle": grouped("application_cycle"),
        "by_program": grouped("program"),
        "by_draft_status": grouped("draft_status"),
        "by_outcome": grouped("outcome"),
    }


@router.get("/portfolio")
def portfolio_report(
    _: AuthenticatedUser,
    cycle: int | None = Query(default=None, ge=2000, le=2200),
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> dict:
    total, items = _report_items(db, cycle, start_date, end_date)
    return {"summary": _summary(items), "items": items, "total": total}


def _csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/portfolio.csv")
def export_portfolio_csv(
    _: AuthenticatedUser,
    cycle: int | None = Query(default=None, ge=2000, le=2200),
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> Response:
    _, items = _report_items(db, cycle, start_date, end_date)
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(_HEADER)
    for item in items:
        writer.writerow(_csv_cell(item[field]) for field in _FIELDS)
    return Response(
        output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="grant-portfolio-report.csv"'},
    )
