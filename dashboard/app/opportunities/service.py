"""Business logic for creating and merging opportunities from validated LLM output.

A grant seen again (same title, compatible funder) is merged into the existing
row: missing fields are filled in, new requirements and documents are added,
and nothing a human may have edited is overwritten.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.db.models import Document, Opportunity, Requirement
from app.extraction.validation import ValidOpportunity
from app.opportunities import repository

log = logging.getLogger(__name__)


@dataclass
class DocumentInput:
    filename: str
    s3_object_key: str
    extracted_text: str | None


def _initial_status(deadline: date | None) -> str:
    return "expired" if deadline and deadline < date.today() else "needs_review"


def save_opportunity(
    db: Session, opp: ValidOpportunity, documents: list[DocumentInput]
) -> tuple[Opportunity, bool]:
    """Insert or merge one opportunity. Returns (row, created)."""

    row = repository.find_opportunity(db, opp.title, opp.funder)
    created = row is None
    if row is None:
        row = repository.add_opportunity(
            db,
            Opportunity(
                title=opp.title,
                funder=opp.funder,
                deadline=opp.deadline,
                award_amount=opp.award_amount,
                status=_initial_status(opp.deadline),
            ),
        )
    else:
        row.funder = row.funder or opp.funder
        row.award_amount = row.award_amount or opp.award_amount
        if row.deadline is None:
            row.deadline = opp.deadline
        elif row.status == "expired" and opp.deadline and opp.deadline >= date.today():
            # A new funding cycle for a grant we already know.
            row.deadline = opp.deadline
            row.status = "needs_review"

    known_requirements = {r.description.lower() for r in row.requirements}
    for req in opp.requirements:
        if req.description.lower() not in known_requirements:
            known_requirements.add(req.description.lower())
            row.requirements.append(
                Requirement(
                    description=req.description,
                    application_type=req.application_type,
                    evidence_text=req.evidence_text,
                )
            )

    known_keys = {d.s3_object_key for d in row.documents}
    for doc in documents:
        if doc.s3_object_key not in known_keys:
            row.documents.append(
                Document(
                    filename=doc.filename,
                    s3_object_key=doc.s3_object_key,
                    extracted_text=doc.extracted_text,
                )
            )

    log.info(
        "%s opportunity %d %r (deadline=%s, amount=%s, evidence_found=%s)",
        "created" if created else "merged into",
        row.opportunity_id,
        row.title,
        row.deadline,
        row.award_amount,
        opp.evidence_found,
    )
    return row, created
