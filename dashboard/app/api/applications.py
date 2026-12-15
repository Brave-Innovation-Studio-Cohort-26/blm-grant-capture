"""Cycle-specific grant application, decision, and receipt endpoints."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.api.auth import AuthenticatedUser
from app.db.database import get_db, get_worker_session_factory
from app.db.models import (
    ApplicationStatusEvent,
    GrantApplication,
    GrantReceipt,
    Opportunity,
    UserRole,
)
from app.pipeline.audit import record_audit
from app.pipeline.rules import GateError, require

router = APIRouter(prefix="/applications", tags=["applications"])
DRAFT_STATUSES = (
    "not_started",
    "drafting",
    "internal_review",
    "ready_to_submit",
    "submitted",
    "blocked",
    "withdrawn",
)


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ApplicationCreate(_Body):
    application_cycle: int = Field(ge=2000, le=2200)
    requested_amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class ApplicationUpdate(_Body):
    draft_status: Literal[
        "not_started", "drafting", "internal_review", "ready_to_submit", "submitted",
        "blocked", "withdrawn",
    ] | None = None
    requested_amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class DecisionUpdate(_Body):
    outcome: Literal["approved", "denied"]
    awarded_amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    decision_at: date | None = None


class ReceiptCreate(_Body):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    received_on: date
    note: str | None = Field(default=None, max_length=1000)


def _worker() -> Session:
    try:
        return get_worker_session_factory()()
    except (RuntimeError, ValueError) as error:
        raise HTTPException(503, "Write access is not configured.") from error


def _effective_role(db: Session, user: dict) -> str:
    try:
        role = db.scalar(select(UserRole.role).where(UserRole.user_id == uuid.UUID(user["id"])))
        return role or "viewer"
    except (ValueError, KeyError):
        return "viewer"


def _need(db: Session, user: dict, role: str, action: str) -> None:
    try:
        require(_effective_role(db, user), role, action)
    except GateError as error:
        raise HTTPException(
            403 if error.code == "forbidden" else 422,
            {"code": error.code, "message": error.message, "fields": error.fields},
        ) from error


def _event(
    db: Session,
    application: GrantApplication,
    user: dict,
    field: str,
    previous: str | None,
    current: str,
) -> None:
    db.add(
        ApplicationStatusEvent(
            application_id=application.id,
            actor_id=uuid.UUID(user["id"]),
            actor_email=user.get("email"),
            field=field,
            from_value=previous,
            to_value=current,
        )
    )


def _read_items(
    db: Session,
    *,
    opportunity_id: int | None = None,
    cycle: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[int, list[dict]]:
    statement = (
        select(GrantApplication, Opportunity.title, Opportunity.funder, Opportunity.program)
        .join(Opportunity, Opportunity.opportunity_id == GrantApplication.opportunity_id)
    )
    if opportunity_id is not None:
        statement = statement.where(GrantApplication.opportunity_id == opportunity_id)
    if cycle is not None:
        statement = statement.where(GrantApplication.application_cycle == cycle)
    activity_date = func.coalesce(GrantApplication.submitted_at, cast(GrantApplication.created_at, Date))
    if start_date is not None:
        statement = statement.where(activity_date >= start_date)
    if end_date is not None:
        statement = statement.where(activity_date <= end_date)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    ordered = statement.order_by(GrantApplication.application_cycle.desc(), GrantApplication.id.desc())
    if limit is not None:
        ordered = ordered.limit(limit).offset(offset)
    records = db.execute(ordered).all()
    if not records:
        return int(total), []

    application_ids = [application.id for application, _, _, _ in records]
    receipt_rows = db.execute(
        select(GrantReceipt)
        .where(GrantReceipt.application_id.in_(application_ids))
        .order_by(GrantReceipt.application_id, GrantReceipt.received_on, GrantReceipt.id)
    ).scalars().all()
    events_rows = db.execute(
        select(ApplicationStatusEvent)
        .where(ApplicationStatusEvent.application_id.in_(application_ids))
        .order_by(ApplicationStatusEvent.application_id, ApplicationStatusEvent.id.desc())
    ).scalars().all()

    receipts_by_application: dict[int, list[GrantReceipt]] = defaultdict(list)
    for receipt in receipt_rows:
        receipts_by_application[receipt.application_id].append(receipt)

    history_by_application: dict[int, list[ApplicationStatusEvent]] = defaultdict(list)
    for event in events_rows:
        history_by_application[event.application_id].append(event)

    items = []
    for application, title, funder, program in records:
        receipt_rows_for_app = receipts_by_application.get(application.id, [])
        history = history_by_application.get(application.id, [])
        received = sum((receipt.amount for receipt in receipt_rows_for_app), Decimal(0))
        items.append({
            "id": application.id,
            "opportunity_id": application.opportunity_id,
            "title": title,
            "funder": funder,
            "program": program,
            "application_cycle": application.application_cycle,
            "draft_status": application.draft_status,
            "outcome": application.outcome,
            "requested_amount": application.requested_amount,
            "awarded_amount": application.awarded_amount,
            "submitted_at": application.submitted_at,
            "decision_at": application.decision_at,
            "created_at": application.created_at,
            "received_total": received,
            "outstanding_amount": (
                max(application.awarded_amount - received, Decimal(0))
                if application.awarded_amount is not None else None
            ),
            "receipts": [
                {"id": receipt.id, "amount": receipt.amount, "received_on": receipt.received_on,
                 "note": receipt.note}
                for receipt in receipt_rows_for_app
            ],
            "history": [
                {"field": event.field, "from_value": event.from_value, "to_value": event.to_value,
                 "actor_email": event.actor_email, "at": event.at}
                for event in history
            ],
        })
    return int(total), items


@router.get("")
def list_applications(
    _: AuthenticatedUser,
    opportunity_id: int | None = Query(default=None, ge=1),
    cycle: int | None = Query(default=None, ge=2000, le=2200),
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    page: int | None = Query(default=None, ge=1),
    page_size: int | None = Query(default=None, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must be on or before end_date.")
    if page_size is not None:
        limit = page_size
    if page is not None:
        offset = (page - 1) * limit
    total, items = _read_items(
        db,
        opportunity_id=opportunity_id,
        cycle=cycle,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/opportunities/{opportunity_id}", status_code=201)
def create_application(
    opportunity_id: int, body: ApplicationCreate, user: AuthenticatedUser
) -> dict:
    with _worker() as db:
        _need(db, user, "contributor", "create grant applications")
        opportunity = db.get(Opportunity, opportunity_id)
        if opportunity is None:
            raise HTTPException(404, "Grant profile not found.")
        exists = db.scalar(select(GrantApplication.id).where(
            GrantApplication.opportunity_id == opportunity_id,
            GrantApplication.application_cycle == body.application_cycle,
        ))
        if exists is not None:
            raise HTTPException(409, "An application already exists for this grant cycle.")
        application = GrantApplication(
            opportunity_id=opportunity_id,
            application_cycle=body.application_cycle,
            requested_amount=body.requested_amount,
            portal_url=opportunity.application_url,
            portal_url_source="automatic" if opportunity.application_url else None,
            created_by=uuid.UUID(user["id"]),
        )
        db.add(application)
        db.flush()
        _event(db, application, user, "draft_status", None, application.draft_status)
        record_audit(db, entity_type="application", entity_id=application.id, action="create", actor=user,
                     before=None, after={"opportunity_id": opportunity_id, "application_cycle": application.application_cycle,
                                         "draft_status": application.draft_status, "requested_amount": application.requested_amount,
                                         "portal_url": application.portal_url})
        db.commit()
        return {"id": application.id, "opportunity_id": opportunity_id,
                "application_cycle": application.application_cycle}


@router.patch("/{application_id}")
def update_application(
    application_id: int, body: ApplicationUpdate, user: AuthenticatedUser
) -> dict:
    with _worker() as db:
        _need(db, user, "contributor", "update application preparation")
        application = db.get(GrantApplication, application_id, with_for_update=True)
        if application is None:
            raise HTTPException(404, "Application not found.")
        before = {"draft_status": application.draft_status, "requested_amount": application.requested_amount,
                  "submitted_at": application.submitted_at}
        if body.draft_status is not None:
            if application.outcome in {"approved", "denied"} and body.draft_status != application.draft_status:
                raise HTTPException(409, "A decided application cannot change draft status.")
            if body.draft_status == "submitted":
                raise HTTPException(
                    409,
                    "Use the submission workflow to record a real submission with confirmation evidence.",
                )
            if body.draft_status == "ready_to_submit":
                from app.db.models import ApplicationReview
                latest_review = db.scalar(
                    select(ApplicationReview)
                    .where(ApplicationReview.application_id == application.id)
                    .order_by(ApplicationReview.created_at.desc())
                )
                if latest_review is None or latest_review.decision != "approved":
                    raise HTTPException(409, "An administrator must approve the latest internal review before the application can be marked Ready to submit.")
            if application.draft_status != body.draft_status:
                previous = application.draft_status
                application.draft_status = body.draft_status
                _event(db, application, user, "draft_status", previous, body.draft_status)
        if "requested_amount" in body.model_fields_set:
            application.requested_amount = body.requested_amount
        application.updated_at = datetime.now(timezone.utc)
        after = {"draft_status": application.draft_status, "requested_amount": application.requested_amount,
                 "submitted_at": application.submitted_at}
        if before != after:
            record_audit(db, entity_type="application", entity_id=application.id, action="update", actor=user,
                         before=before, after=after)
        db.commit()
        return {"id": application.id, "draft_status": application.draft_status,
                "submitted_at": application.submitted_at}


@router.post("/{application_id}/decision")
def record_decision(
    application_id: int, body: DecisionUpdate, user: AuthenticatedUser
) -> dict:
    with _worker() as db:
        _need(db, user, "grant_writer", "record application decisions")
        application = db.get(GrantApplication, application_id, with_for_update=True)
        if application is None:
            raise HTTPException(404, "Application not found.")
        if application.outcome != "pending":
            raise HTTPException(409, "This application already has a recorded decision.")
        if application.submitted_at is None:
            raise HTTPException(422, "Submit the application before recording a decision.")
        if body.outcome == "approved" and body.awarded_amount is None:
            raise HTTPException(422, "An approved application requires an awarded amount.")
        if body.outcome == "denied" and body.awarded_amount is not None:
            raise HTTPException(422, "A denied application cannot have an awarded amount.")
        previous = application.outcome
        before = {"outcome": application.outcome, "awarded_amount": application.awarded_amount,
                  "decision_at": application.decision_at}
        application.outcome = body.outcome
        application.awarded_amount = body.awarded_amount
        application.decision_at = body.decision_at or date.today()
        application.updated_at = datetime.now(timezone.utc)
        if previous != application.outcome:
            _event(db, application, user, "outcome", previous, application.outcome)
        record_audit(db, entity_type="application", entity_id=application.id, action="decision", actor=user,
                     before=before, after={"outcome": application.outcome, "awarded_amount": application.awarded_amount,
                                           "decision_at": application.decision_at})
        db.commit()
        return {"id": application.id, "outcome": application.outcome,
                "awarded_amount": application.awarded_amount,
                "decision_at": application.decision_at}


@router.post("/{application_id}/receipts", status_code=201)
def record_receipt(
    application_id: int, body: ReceiptCreate, user: AuthenticatedUser
) -> dict:
    with _worker() as db:
        _need(db, user, "grant_writer", "record award receipts")
        application = db.get(GrantApplication, application_id, with_for_update=True)
        if application is None:
            raise HTTPException(404, "Application not found.")
        if application.outcome != "approved" or application.awarded_amount is None:
            raise HTTPException(422, "Receipts can only be recorded for an awarded application.")
        if body.received_on > date.today():
            raise HTTPException(422, "A receipt date cannot be in the future.")
        received = db.scalar(
            select(func.coalesce(func.sum(GrantReceipt.amount), 0)).where(
                GrantReceipt.application_id == application.id
            )
        )
        received = Decimal(str(received or 0))
        if received + body.amount > application.awarded_amount:
            raise HTTPException(422, "Receipt total cannot exceed the recorded award amount.")
        receipt = GrantReceipt(
            application_id=application.id,
            amount=body.amount,
            received_on=body.received_on,
            note=body.note,
            created_by=uuid.UUID(user["id"]),
        )
        db.add(receipt)
        db.flush()
        record_audit(db, entity_type="receipt", entity_id=receipt.id, action="receipt_recorded", actor=user,
                     before=None, after={"application_id": application.id, "amount": receipt.amount,
                                         "received_on": receipt.received_on, "note": receipt.note})
        db.commit()
        return {"id": receipt.id, "received_total": received + body.amount,
                "outstanding_amount": application.awarded_amount - received - body.amount}
