"""Pydantic models defining what valid LLM output looks like.

These are also sent to the LLM as the response schema, so they stay simple:
no default values (Gemini rejects them; Claude structured outputs ignore them), dates as YYYY-MM-DD strings and
amounts as plain numbers. validation.py turns them into real dates/decimals.
"""

from typing import Literal

from pydantic import BaseModel, Field

ApplicationType = Literal["email_letter", "web_form", "application"]


class ExtractedRequirement(BaseModel):
    description: str = Field(description="One thing an applicant must be or do to apply.")
    application_type: ApplicationType = Field(
        description="email_letter: apply by emailing a letter or LOI; web_form: an online form "
        "or portal; application: a formal application or anything else."
    )
    evidence_text: str | None = Field(
        description="Exact quote from the source supporting this requirement, or null."
    )


class ExtractedOpportunity(BaseModel):
    title: str = Field(description="Program or opportunity name as written in the source.")
    funder: str | None = Field(description="Organization offering the money, or null.")
    deadline: str | None = Field(
        description="Earliest stated application deadline as YYYY-MM-DD, or null if not stated, "
        "rolling, or missing a day."
    )
    award_amount: float | None = Field(
        description="Largest single award in US dollars, or null if not stated."
    )
    evidence_text: str = Field(
        description="Short exact quote from the source that names this opportunity."
    )
    requirements: list[ExtractedRequirement]


class ExtractionResult(BaseModel):
    opportunities: list[ExtractedOpportunity]
