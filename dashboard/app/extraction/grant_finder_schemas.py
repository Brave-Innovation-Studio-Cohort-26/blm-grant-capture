"""Structured data contract for Grant Finder research and bulk uploads.

Kept separate from the Gmail alert schema so directory research and uploaded
source documents can evolve without changing scheduled email extraction.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SupportType = Literal["cash_grant", "in_kind_donation", "sponsorship", "other"]
ProgramType = Literal[
    "Brave Pets",
    "Brayden's Books",
    "Brave Friends Adventures",
    "Organization-wide support",
    "Pet Center Expansion",
]
Disposition = Literal[
    "Ready for review",
    "Verify",
    "Partner or invitation needed",
    "Monitor",
    "Exclude",
]
Timing = Literal["Urgent", "Main window", "Rolling", "Monitor", "Unknown"]


class SourceConflict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str = Field(description="Field with conflicting published values.")
    values: list[str] = Field(description="Each conflicting value, kept verbatim where practical.")
    source_urls: list[str] = Field(description="Official source URLs supporting each value.")


class GrantFinderRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str
    evidence_text: str | None


class GrantFinderOpportunity(BaseModel):
    """One funder, distinct program/donation route, and funding cycle."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(description="Published opportunity, program, or donation route name.")
    funder: str | None
    support_type: SupportType
    program: ProgramType
    disposition: Disposition
    disposition_reason: str | None
    next_action: str | None
    next_deadline: str | None = Field(description="Next actionable step deadline, ISO YYYY-MM-DD, or null.")
    full_proposal_deadline: str | None = Field(description="Full proposal deadline, ISO YYYY-MM-DD, or null.")
    timing: Timing
    cycle: str | None
    proposed_use: str | None
    applicant_location: str | None
    project_location: str | None
    beneficiary_area: str | None
    applicant_route: str | None
    published_amount_min: float | None
    published_amount_max: float | None
    published_quantity: str | None
    historical_award: float | None
    suggested_ask: float | None
    required_step: str | None
    eligibility_and_restrictions: str | None
    official_url: str | None
    source_section: str | None
    evidence_text: str | None
    discovery_urls: list[str]
    permitted_use: str | None
    lead_time: str | None
    frequency_limit: str | None
    fulfillment_terms: str | None
    event_date: str | None
    date_checked: str | None
    source_conflicts: list[SourceConflict]
    missing_fields: list[str]
    requirements: list[GrantFinderRequirement]


class GrantFinderExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    opportunities: list[GrantFinderOpportunity]
