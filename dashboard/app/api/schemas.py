"""Public response models for the dashboard API."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class OpportunityStatus(StrEnum):
    NEEDS_REVIEW = "needs_review"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    EXPIRED = "expired"


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    application_type: str
    evidence_text: str | None
    ai_rating: int | None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    created_at: datetime


class OpportunitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    opportunity_id: int
    title: str
    funder: str | None
    support_type: str = "cash_grant"
    deadline: date | None
    award_amount: Decimal | None
    status: OpportunityStatus
    created_at: datetime
    stage: int = 0
    outcome: str = "pending"
    reviewed: bool = False
    qualified: bool = False
    program: str = "General/Other"
    cycle: str | None = None
    timeline: str | None = None
    decision_process: str | None = None
    notes: str | None = None
    source: str | None = None
    version: int = 1
    application_url: str | None = None
    application_url_kind: str | None = None
    application_url_status: str | None = None


class OpportunityDetail(OpportunitySummary):
    requirements: list[RequirementResponse]
    documents: list[DocumentResponse]


class OpportunityListResponse(BaseModel):
    items: list[OpportunitySummary]
    total: int
    limit: int
    offset: int


class IngestionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    gmail_message_id: str
    status: str
    attempts: int
    started_at: datetime | None
    next_retry_at: datetime | None
    processed_at: datetime | None
    opportunity_count: int | None
    last_error: str | None


class IngestionRunListResponse(BaseModel):
    items: list[IngestionRunResponse]
