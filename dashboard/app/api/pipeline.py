"""Pipeline endpoints: summary, stage transitions, award decisions, tasks.

Reads use the read-only `grants_api` session. Every write uses the separate
`grants_app` session, is authenticated, runs through app.pipeline.rules, checks
the grant's `version` (optimistic locking), and records an audit event.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import AuthenticatedUser
from app.api.schemas import OpportunityListResponse, OpportunitySummary
from app.db.database import get_db, get_worker_session_factory
from app.db.models import Opportunity, PipelineTask, StageEvent, UserRole
from app.opportunities import repository
from app.pipeline import csv_export, legacy_import, rules
from app.pipeline.audit import record_audit

router = APIRouter(prefix="/pipeline", tags=["pipeline"])
_STATUS = {"forbidden": 403, "gate_not_met": 422, "invalid": 422}


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TransitionRequest(_Body):
    to_stage: int = Field(ge=1, le=rules.LAST_STAGE)
    version: int = Field(ge=1)
    confirm_fit: bool | None = None
    confirmed: bool | None = None
    timeline: str | None = Field(default=None, max_length=500)
    decision_process: str | None = Field(default=None, max_length=2000)
    award_amount: Decimal | None = None
    deadline: date | None = None


class AwardRequest(_Body):
    outcome: Literal["won", "lost"]
    version: int = Field(ge=1)


class DetailsRequest(_Body):
    version: int = Field(ge=1)
    title: str | None = Field(default=None, max_length=200)
    funder: str | None = Field(default=None, max_length=200)
    program: str | None = None
    cycle: str | None = Field(default=None, max_length=4)
    notes: str | None = Field(default=None, max_length=3000)
    timeline: str | None = Field(default=None, max_length=500)
    decision_process: str | None = Field(default=None, max_length=2000)
    deadline: date | None = None
    award_amount: Decimal | None = None


class NewOpportunityRequest(_Body):
    title: str = Field(min_length=1, max_length=200)
    funder: str | None = Field(default=None, max_length=200)
    program: str | None = None
    cycle: str | None = Field(default=None, max_length=4)
    deadline: date | None = None
    award_amount: Decimal | None = None
    notes: str | None = Field(default=None, max_length=3000)


class RoleRequest(_Body):
    user_id: uuid.UUID
    role: Literal["viewer", "contributor", "grant_writer", "admin"] | None


class LegacyBackupRequest(_Body):
    backup: dict


class TaskRequest(_Body):
    title: str | None = Field(default=None, max_length=200)
    due: date | None = None
    opportunity_id: int | None = None
    done: bool | None = None


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _worker() -> Session:
    try:
        return get_worker_session_factory()()
    except (RuntimeError, ValueError) as error:
        raise HTTPException(503, "Write access is not configured.") from error


def _fail(error: rules.GateError) -> HTTPException:
    return HTTPException(
        _STATUS.get(error.code, 422),
        {"code": error.code, "message": error.message, "fields": error.fields},
    )


def _role(db: Session, user: dict) -> str | None:
    try:
        return db.scalar(select(UserRole.role).where(UserRole.user_id == uuid.UUID(user["id"])))
    except (ValueError, KeyError):
        return None


def _need(db: Session, user: dict, minimum: str, action: str) -> str:
    role = _role(db, user)
    try:
        rules.require(role, minimum, action)
    except rules.GateError as error:
        raise _fail(error) from error
    return rules.effective_role(role)


def _locked(db: Session, opportunity_id: int, version: int) -> Opportunity:
    opp = db.scalars(
        select(Opportunity).where(Opportunity.opportunity_id == opportunity_id).with_for_update()
    ).first()
    if opp is None:
        raise HTTPException(404, "Opportunity not found")
    if opp.version != version:
        raise HTTPException(409, "This grant was changed by someone else. Reload and try again.")
    return opp


def _snapshot(opp: Opportunity) -> dict:
    return {
        k: getattr(opp, k, None)
        for k in ("title", "funder", "support_type", "program", "cycle", "stage", "outcome", "reviewed",
                  "qualified", "timeline", "decision_process", "award_amount", "deadline",
                  "notes", "status", "source", "version")
    }


def _apply(db: Session, opp: Opportunity, updates: dict, user: dict, from_stage: int | None) -> None:
    before = _snapshot(opp)
    for key, value in updates.items():
        setattr(opp, key, value)
    opp.status = rules.status_for(opp.stage, opp.outcome) if (
        "stage" in updates or "outcome" in updates
    ) else opp.status
    opp.version += 1
    opp.updated_at = datetime.now(timezone.utc)
    if "stage" in updates or "outcome" in updates:
        db.add(
            StageEvent(
                opportunity_id=opp.opportunity_id,
                actor_id=uuid.UUID(user["id"]),
                actor_email=user.get("email"),
                from_stage=from_stage,
                to_stage=opp.stage,
                outcome=opp.outcome,
            )
        )
    after = _snapshot(opp)
    if before != after:
        record_audit(db, entity_type="opportunity", entity_id=opp.opportunity_id,
                     action="update", actor=user, before=before, after=after)


@router.get("/me")
def me(user: AuthenticatedUser, db: Session = Depends(get_db)) -> dict:
    role = rules.effective_role(_role(db, user))
    return {"id": user["id"], "email": user.get("email"), "role": role,
            "aal": user["aal"],
            "permissions": {"write": rules.has_role(role, "contributor"),
                            "review": rules.has_role(role, "grant_writer"),
                            "admin": rules.has_role(role, "admin")}}


@router.get("/summary")
def summary(
    _: AuthenticatedUser,
    program: str | None = Query(default=None, max_length=40),
    cycle: str | None = Query(default=None, pattern=r"^[0-9]{4}$"),
    db: Session = Depends(get_db),
) -> dict:
    """Everything the Grant pipeline tab shows. `program` and `cycle` narrow the view;
    the program mix honors `cycle` only, so another program can still be chosen."""
    if program is not None and program not in rules.PROGRAMS:
        raise HTTPException(422, {"code": "invalid", "message": "Choose a listed program.", "fields": ["program"]})
    scope = [Opportunity.cycle == cycle] if cycle else []
    rows = db.execute(
        select(
            Opportunity.stage,
            Opportunity.outcome,
            Opportunity.program,
            func.count(),
            func.coalesce(func.sum(Opportunity.award_amount), 0),
        ).where(*scope).group_by(Opportunity.stage, Opportunity.outcome, Opportunity.program)
    ).all()
    stages = [{"stage": i, "name": n, "count": 0, "amount": Decimal(0)} for i, n in enumerate(rules.STAGES)]
    programs = {p: Decimal(0) for p in rules.PROGRAMS}
    open_total = active = Decimal(0)
    open_count = active_count = total = 0
    for stage, outcome, prog, count, amount in rows:
        amount = Decimal(str(amount or 0))
        if rules.is_open(stage, outcome):
            programs[prog] += amount
        if program and prog != program:
            continue
        total += count
        stages[stage]["count"] += count
        stages[stage]["amount"] += amount
        if rules.is_open(stage, outcome):
            open_total += amount
            open_count += count
        if stage >= 6:
            active += amount
            active_count += count
    today = _today()
    is_open_task = PipelineTask.done.is_(False)
    tasks_open, tasks_due_today, tasks_due_soon = (
        db.scalar(select(func.count()).select_from(PipelineTask).where(is_open_task, *extra)) or 0
        for extra in ([], [PipelineTask.due == today], [PipelineTask.due <= today + timedelta(days=7)])
    )
    open_now = or_(Opportunity.stage < rules.AWARD_STAGE,
                   and_(Opportunity.stage == rules.AWARD_STAGE, Opportunity.outcome == "pending"))
    view = scope + ([Opportunity.program == program] if program else [])
    upcoming = db.scalars(
        select(Opportunity)
        .where(*view, open_now, Opportunity.stage >= 2, Opportunity.deadline.is_not(None), Opportunity.deadline >= today)
        .order_by(Opportunity.deadline, Opportunity.opportunity_id).limit(6)
    ).all()
    cycles = db.scalars(select(Opportunity.cycle).where(Opportunity.cycle.is_not(None)).distinct().order_by(Opportunity.cycle)).all()
    return {
        "total_grants": total,
        "upcoming": [{"opportunity_id": g.opportunity_id, "title": g.title, "funder": g.funder,
                      "deadline": g.deadline, "stage": g.stage} for g in upcoming],
        "cycles": list(cycles),
        "stages": stages,
        "programs": [{"program": p, "amount": a} for p, a in programs.items()],
        "open_total": open_total,
        "open_count": open_count,
        "active_awards": active,
        "active_count": active_count,
        "applications_in_progress": stages[3]["count"],
        "applications_amount": stages[3]["amount"],
        "tasks_due_soon": tasks_due_soon,
        "tasks_due_today": tasks_due_today,
        "tasks_open": tasks_open,
    }


@router.get("/grants")
def list_grants(
    _: AuthenticatedUser,
    stage: int | None = Query(default=None, ge=0, le=rules.LAST_STAGE),
    program: str | None = None,
    cycle: str | None = Query(default=None, pattern=r"^[0-9]{4}$"),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> OpportunityListResponse:
    stmt = select(Opportunity)
    if stage is not None:
        stmt = stmt.where(Opportunity.stage == stage)
    if program:
        stmt = stmt.where(Opportunity.program == program)
    if cycle:
        stmt = stmt.where(Opportunity.cycle == cycle)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(Opportunity.title).like(like), func.lower(Opportunity.funder).like(like))
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(Opportunity.deadline.asc().nulls_last(), Opportunity.opportunity_id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return OpportunityListResponse(
        items=[OpportunitySummary.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/opportunities", status_code=201)
def create_opportunity(body: NewOpportunityRequest, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        _need(db, user, "contributor", "add opportunities")
        try:
            data = rules.plan_new(body.model_dump(), _today())
        except rules.GateError as error:
            raise _fail(error) from error
        if repository.find_opportunity(db, data["title"], data["funder"]) is not None:
            raise HTTPException(409, "This opportunity already exists.")
        opp = Opportunity(**data)
        db.add(opp)
        db.flush()
        db.add(
            StageEvent(
                opportunity_id=opp.opportunity_id,
                actor_id=uuid.UUID(user["id"]),
                actor_email=user.get("email"),
                from_stage=None,
                to_stage=0,
                outcome="pending",
            )
        )
        record_audit(db, entity_type="opportunity", entity_id=opp.opportunity_id, action="create", actor=user,
                     before=None, after=_snapshot(opp))
        db.commit()
        return {"opportunity_id": opp.opportunity_id, "version": opp.version}


@router.post("/opportunities/{opportunity_id}/transition")
def transition(opportunity_id: int, body: TransitionRequest, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        opp = _locked(db, opportunity_id, body.version)
        try:
            updates = rules.plan_transition(
                _snapshot(opp),
                body.to_stage,
                body.model_dump(exclude={"to_stage", "version"}, exclude_unset=True),
                _role(db, user),
            )
        except rules.GateError as error:
            raise _fail(error) from error
        _apply(db, opp, updates, user, opp.stage)
        db.commit()
        return {"stage": opp.stage, "version": opp.version, "status": opp.status}


@router.post("/opportunities/{opportunity_id}/award")
def award(opportunity_id: int, body: AwardRequest, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        opp = _locked(db, opportunity_id, body.version)
        try:
            updates = rules.plan_award(_snapshot(opp), body.outcome, _role(db, user))
        except rules.GateError as error:
            raise _fail(error) from error
        _apply(db, opp, updates, user, opp.stage)
        db.commit()
        return {"outcome": opp.outcome, "version": opp.version, "status": opp.status}


@router.post("/opportunities/{opportunity_id}/details")
def edit_details(opportunity_id: int, body: DetailsRequest, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        _need(db, user, "contributor", "edit grant details")
        opp = _locked(db, opportunity_id, body.version)
        try:
            updates = rules.plan_details(
                _snapshot(opp), body.model_dump(exclude={"version"}, exclude_unset=True)
            )
        except rules.GateError as error:
            raise _fail(error) from error
        _apply(db, opp, updates, user, None)
        db.commit()
        return {"version": opp.version}


@router.get("/tasks")
def list_tasks(
    _: AuthenticatedUser,
    include_done: bool = False,
    opportunity_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(PipelineTask, Opportunity.title).outerjoin(
        Opportunity, Opportunity.opportunity_id == PipelineTask.opportunity_id
    )
    if not include_done:
        stmt = stmt.where(PipelineTask.done.is_(False))
    if opportunity_id is not None:
        stmt = stmt.where(PipelineTask.opportunity_id == opportunity_id)
    rows = db.execute(stmt.order_by(PipelineTask.done, PipelineTask.due, PipelineTask.id).limit(limit)).all()
    return {
        "items": [
            {"id": t.id, "title": t.title, "due": t.due, "done": t.done,
             "opportunity_id": t.opportunity_id, "opportunity_title": title}
            for t, title in rows
        ]
    }


@router.post("/tasks", status_code=201)
def create_task(body: TaskRequest, user: AuthenticatedUser) -> dict:
    if not (body.title and body.title.strip()) or body.due is None:
        raise HTTPException(422, {"code": "invalid", "message": "A task needs a title and due date.", "fields": ["title", "due"]})
    with _worker() as db:
        _need(db, user, "contributor", "manage tasks")
        if body.opportunity_id is not None and db.get(Opportunity, body.opportunity_id) is None:
            raise HTTPException(404, "Opportunity not found")
        task = PipelineTask(
            title=body.title.strip(), due=body.due, opportunity_id=body.opportunity_id,
            created_by=uuid.UUID(user["id"]),
        )
        db.add(task)
        db.commit()
        return {"id": task.id}


@router.post("/tasks/{task_id}/update")
def update_task(task_id: int, body: TaskRequest, user: AuthenticatedUser) -> dict:
    with _worker() as db:
        _need(db, user, "contributor", "manage tasks")
        task = db.get(PipelineTask, task_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        if body.title is not None:
            if not body.title.strip():
                raise HTTPException(422, {"code": "invalid", "message": "A task needs a title.", "fields": ["title"]})
            task.title = body.title.strip()
        if body.due is not None:
            task.due = body.due
        if body.done is not None:
            task.done = body.done
        db.commit()
        return {"id": task.id, "done": task.done}


@router.post("/tasks/{task_id}/delete", status_code=204)
def delete_task(task_id: int, user: AuthenticatedUser) -> None:
    with _worker() as db:
        _need(db, user, "contributor", "manage tasks")
        task = db.get(PipelineTask, task_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        db.delete(task)
        db.commit()


def _require_admin(db: Session, user: dict) -> None:
    if _role(db, user) != "admin":
        raise HTTPException(403, {"code": "forbidden", "message": "Only an admin can do this.", "fields": []})


def _require_aal2(user: dict) -> None:
    if user.get("aal") != "aal2":
        raise HTTPException(
            403,
            {"code": "mfa_required", "message": "Complete multi-factor authentication to manage roles.",
             "fields": []},
        )


@router.get("/roles")
def list_roles(user: AuthenticatedUser, db: Session = Depends(get_db)) -> dict:
    _require_admin(db, user)
    _require_aal2(user)
    rows = db.scalars(select(UserRole).order_by(UserRole.role, UserRole.user_id)).all()
    return {"items": [{"user_id": str(r.user_id), "role": r.role} for r in rows]}


@router.post("/roles")
def set_role(body: RoleRequest, user: AuthenticatedUser) -> dict:
    """Change one user's role with MFA, audit, and last-admin safeguards."""
    with _worker() as db:
        _require_admin(db, user)
        _require_aal2(user)
        if str(body.user_id) == str(uuid.UUID(user["id"])) and body.role != "admin":
            raise HTTPException(422, {"code": "invalid", "message": "Admins cannot remove their own access.", "fields": ["role"]})

        row = db.get(UserRole, body.user_id)
        before = {"role": row.role} if row is not None else None
        if row is not None and row.role == "admin" and body.role != "admin":
            admin_count = db.scalar(
                select(func.count()).select_from(UserRole).where(UserRole.role == "admin")
            )
            if admin_count <= 1:
                raise HTTPException(
                    409,
                    {"code": "last_admin", "message": "At least one administrator must remain.", "fields": ["role"]},
                )

        changed = False
        if body.role is None:
            if row is not None:
                db.delete(row)
                action = "role_removed"
                changed = True
        elif row is None:
            row = UserRole(user_id=body.user_id, role=body.role)
            db.add(row)
            action = "role_created"
            changed = True
        elif row.role != body.role:
            row.role = body.role
            action = "role_updated"
            changed = True

        if changed:
            record_audit(
                db,
                entity_type="user_role",
                entity_id=body.user_id,
                action=action,
                actor=user,
                before=before,
                after={"role": body.role} if body.role is not None else None,
            )
            try:
                db.commit()
            except IntegrityError as error:
                db.rollback()
                constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
                if constraint == "user_roles_last_admin_guard":
                    raise HTTPException(
                        409,
                        {"code": "last_admin", "message": "At least one administrator must remain.", "fields": ["role"]},
                    ) from error
                raise
        return {"user_id": str(body.user_id), "role": body.role, "changed": changed}


@router.post("/imports/legacy-backup")
def import_legacy_backup(body: LegacyBackupRequest, user: AuthenticatedUser) -> dict:
    """One-time migration of a JSON backup from the original browser-only dashboard."""
    try:
        converted = legacy_import.convert_backup(body.backup)
    except rules.GateError as error:
        raise _fail(error) from error
    actor = uuid.UUID(user["id"])
    with _worker() as db:
        _require_admin(db, user)
        new_ids: dict[str, int] = {}
        duplicates = 0
        for item in converted["grants"]:
            fields = {k: v for k, v in item.items() if k != "legacy_id"}
            existing = repository.find_opportunity(db, fields["title"], fields["funder"])
            if existing is not None:
                duplicates += 1
                continue
            opp = Opportunity(**fields)
            db.add(opp)
            db.flush()
            new_ids[item["legacy_id"]] = opp.opportunity_id
            db.add(StageEvent(opportunity_id=opp.opportunity_id, actor_id=actor, actor_email=user.get("email"),
                              from_stage=None, to_stage=opp.stage, outcome=opp.outcome))
            record_audit(db, entity_type="opportunity", entity_id=opp.opportunity_id, action="create",
                         actor=user, before=None, after=_snapshot(opp))
        tasks = 0
        for item in converted["tasks"]:
            link = item["legacy_grant_id"]
            if link is not None and link not in new_ids:
                continue
            db.add(PipelineTask(title=item["title"], due=item["due"], done=item["done"],
                                opportunity_id=new_ids.get(link), created_by=actor))
            tasks += 1
        db.commit()
    return {"imported": len(new_ids), "duplicates": duplicates, "tasks": tasks,
            "rejected": converted["rejected"][:50], "rejected_total": len(converted["rejected"])}


@router.get("/opportunities/{opportunity_id}")
def get_opportunity(opportunity_id: int, _: AuthenticatedUser, db: Session = Depends(get_db)) -> OpportunitySummary:
    opp = db.get(Opportunity, opportunity_id)
    if opp is None:
        raise HTTPException(404, "Opportunity not found")
    return OpportunitySummary.model_validate(opp)


@router.get("/opportunities/{opportunity_id}/events")
def opportunity_events(opportunity_id: int, _: AuthenticatedUser, db: Session = Depends(get_db)) -> dict:
    if db.get(Opportunity, opportunity_id) is None:
        raise HTTPException(404, "Opportunity not found")
    rows = db.scalars(
        select(StageEvent).where(StageEvent.opportunity_id == opportunity_id)
        .order_by(StageEvent.id.desc()).limit(100)
    ).all()
    return {"items": [{"from_stage": e.from_stage, "to_stage": e.to_stage, "outcome": e.outcome,
                       "actor_email": e.actor_email, "at": e.at} for e in rows]}


@router.get("/audit-events")
def list_audit_events(
    _: AuthenticatedUser,
    entity_type: Literal["opportunity", "application", "receipt", "user_role"] | None = None,
    entity_id: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    from app.db.models import AuditEvent
    statement = select(AuditEvent)
    if entity_type is not None:
        statement = statement.where(AuditEvent.entity_type == entity_type)
    if entity_id is not None:
        statement = statement.where(AuditEvent.entity_id == entity_id)
    rows = db.scalars(statement.order_by(AuditEvent.id.desc()).limit(limit)).all()
    return {"items": [{"id": row.id, "entity_type": row.entity_type, "entity_id": row.entity_id,
                       "action": row.action, "actor_id": str(row.actor_id), "actor_email": row.actor_email,
                       "before": row.before_state, "after": row.after_state, "at": row.at}
                      for row in rows]}


@router.get("/export.csv")
def export_csv(_: AuthenticatedUser, db: Session = Depends(get_db)) -> Response:
    rows = db.scalars(select(Opportunity).order_by(Opportunity.opportunity_id).limit(50_000)).all()
    body = csv_export.build_csv(
        {k: getattr(g, k) for k in ("title", "funder", "program", "award_amount", "stage", "outcome",
                                    "deadline", "cycle", "timeline", "decision_process", "notes")}
        for g in rows
    )
    return Response(body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="grant-pipeline.csv"'})
