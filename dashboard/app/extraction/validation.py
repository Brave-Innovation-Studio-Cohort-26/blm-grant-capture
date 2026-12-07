"""Code checks on LLM output before anything reaches the database.

Invalid or unsupported values are dropped to null and logged rather than guessed.
Evidence quotes are checked against the normalized source text. Duplicate
opportunities and requirements within one extraction are removed conservatively.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from app.extraction.schemas import ExtractedRequirement, ExtractionResult
from app.opportunities.normalization import normalize_identity

log = logging.getLogger(__name__)

MAX_AMOUNT = Decimal("9999999999.99")


@dataclass
class ValidOpportunity:
    title: str
    funder: str | None
    deadline: date | None
    award_amount: Decimal | None
    evidence_text: str
    evidence_found: bool
    requirements: list[ExtractedRequirement]


def _normalize(text: str) -> str:
    return " ".join(text.split()).lower()


def parse_deadline(value: str | None, title: str) -> date | None:
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value.strip())
    except (AttributeError, TypeError, ValueError):
        log.warning("dropping unparseable deadline %r for %r", value, title)
        return None
    if not 2000 <= parsed.year <= date.today().year + 5:
        log.warning("dropping out-of-range deadline %s for %r", parsed, title)
        return None
    return parsed


def parse_amount(value: float | None, title: str) -> Decimal | None:
    if value is None:
        return None
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise InvalidOperation
        amount = amount.quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        log.warning("dropping invalid amount %r for %r", value, title)
        return None
    if amount <= 0 or amount > MAX_AMOUNT:
        log.warning("dropping out-of-range amount %s for %r", amount, title)
        return None
    return amount


def _validate_requirements(
    requirements: list[ExtractedRequirement], title: str, source: str
) -> list[ExtractedRequirement]:
    validated = []
    seen: set[str] = set()
    for req in requirements:
        description = req.description.strip()
        key = normalize_identity(description)
        if not key or key in seen:
            continue
        seen.add(key)
        evidence = req.evidence_text
        if evidence and _normalize(evidence) not in source:
            log.warning("dropping unverified requirement quote for %r", title)
            evidence = None
        validated.append(
            req.model_copy(update={"description": description, "evidence_text": evidence})
        )
    return validated


def _validate_opportunity(opp, title: str, source: str) -> ValidOpportunity:
    evidence_found = bool(opp.evidence_text) and _normalize(opp.evidence_text) in source
    if not evidence_found:
        log.warning("evidence quote for %r not found in source; flag for review", title)

    return ValidOpportunity(
        title=title,
        funder=(opp.funder or "").strip() or None,
        deadline=parse_deadline(opp.deadline, title),
        award_amount=parse_amount(opp.award_amount, title),
        evidence_text=opp.evidence_text,
        evidence_found=evidence_found,
        requirements=_validate_requirements(opp.requirements, title, source),
    )


def validate(result: ExtractionResult, source_text: str) -> list[ValidOpportunity]:
    source = _normalize(source_text)
    seen: set[str] = set()
    valid: list[ValidOpportunity] = []

    for opp in result.opportunities:
        title = opp.title.strip()
        key = normalize_identity(title)
        if not key or key in seen:
            continue
        seen.add(key)
        valid.append(_validate_opportunity(opp, title, source))
    return valid
