"""Deterministic validation for Grant Finder CSV and document imports."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.extraction.grant_finder_schemas import GrantFinderOpportunity

EASTERN = ZoneInfo("America/New_York")
MATERIAL_FIELDS = (
    "applicant_route",
    "applicant_location",
    "project_location",
    "beneficiary_area",
    "eligibility_and_restrictions",
    "official_url",
    "evidence_text",
)


def eastern_today() -> date:
    return datetime.now(EASTERN).date()


def parse_iso_date(value: Any, field: str) -> tuple[str | None, str | None]:
    if value is None or str(value).strip() == "":
        return None, None
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return date.strptime(raw, fmt).isoformat(), None
        except (ValueError, AttributeError):
            pass
    try:
        return date.fromisoformat(raw).isoformat(), None
    except ValueError:
        return None, f"{field} is not a valid date; use YYYY-MM-DD."


def _amount(value: Any, field: str) -> tuple[float | None, str | None]:
    if value is None or str(value).strip() == "":
        return None, None
    raw = str(value).strip().replace("$", "").replace(",", "").replace("USD", "").strip()
    try:
        amount = Decimal(raw)
    except (InvalidOperation, ValueError):
        return None, f"{field} must be a numeric amount."
    if not amount.is_finite() or amount < 0 or amount > Decimal("100000000000"):
        return None, f"{field} must be between 0 and 100 billion."
    return float(amount), None


def _valid_url(value: str | None) -> bool:
    if not value:
        return True
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return False
    return parsed.scheme in {"https", "http"} and bool(parsed.netloc)


def validate_grant_finder_record(
    raw: dict[str, Any],
    *,
    source_text: str = "",
    as_of: date | None = None,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Return a JSON-safe record and warnings; invalid records return no data."""
    warnings: list[str] = []
    payload = dict(raw)

    for field in ("next_deadline", "full_proposal_deadline", "event_date", "date_checked"):
        parsed, warning = parse_iso_date(payload.get(field), field)
        payload[field] = parsed
        if warning:
            warnings.append(warning)

    for field in ("published_amount_min", "published_amount_max", "historical_award", "suggested_ask"):
        amount, warning = _amount(payload.get(field), field)
        payload[field] = amount
        if warning:
            warnings.append(warning)

    if payload.get("published_amount_min") is not None and payload.get("published_amount_max") is not None:
        if payload["published_amount_min"] > payload["published_amount_max"]:
            warnings.append("published_amount_min cannot exceed published_amount_max.")

    for field in ("official_url",):
        value = payload.get(field)
        if value and not _valid_url(str(value)):
            warnings.append(f"{field} must be an absolute HTTP or HTTPS URL.")

    urls = payload.get("discovery_urls") or []
    if isinstance(urls, str):
        urls = [part.strip() for part in urls.replace("\n", ";").split(";") if part.strip()]
    payload["discovery_urls"] = urls
    if any(not _valid_url(str(url)) for url in urls):
        warnings.append("Every discovery URL must be an absolute HTTP or HTTPS URL.")

    if warnings:
        return None, warnings

    # A missing disposition is conservatively routed to human verification.
    if not payload.get("disposition"):
        payload["disposition"] = "Verify"
        payload["disposition_reason"] = payload.get("disposition_reason") or "No disposition supplied; human verification is required."
        payload["next_action"] = payload.get("next_action") or "Review eligibility, timing, and official source evidence."
        warnings.append("Disposition defaulted to Verify.")

    try:
        model = GrantFinderOpportunity.model_validate(payload)
    except ValidationError as error:
        return None, [f"{item['loc'][0]}: {item['msg']}" for item in error.errors()]

    record = model.model_dump(mode="json")
    missing = set(record.get("missing_fields") or [])
    for field in MATERIAL_FIELDS:
        if not record.get(field):
            missing.add(field)
    record["missing_fields"] = sorted(missing)

    if record["disposition"] == "Ready for review" and (
        "official_url" in missing or "applicant_route" in missing or "eligibility_and_restrictions" in missing
    ):
        record["disposition"] = "Verify"
        record["disposition_reason"] = (
            (record.get("disposition_reason") or "").strip()
            + " Downgraded to Verify because a material eligibility or application-route fact is missing."
        ).strip()
        warnings.append("Ready for review was downgraded to Verify because material facts are missing.")

    evidence = record.get("evidence_text")
    if evidence and source_text:
        normalize = lambda text: " ".join(text.split()).casefold()
        if normalize(evidence) not in normalize(source_text):
            record["evidence_text"] = None
            record["missing_fields"] = sorted(set(record["missing_fields"]) | {"evidence_text"})
            warnings.append("Evidence quote was not found verbatim in the uploaded source.")
    elif evidence and not source_text:
        warnings.append("Evidence could not be checked against source text.")

    deadline = record.get("next_deadline")
    if deadline and record.get("timing") not in {"Rolling", "Monitor"}:
        days = (date.fromisoformat(deadline) - (as_of or eastern_today())).days
        computed = "Urgent" if 0 <= days <= 30 else "Main window" if 31 <= days <= 180 else "Unknown"
        record["timing"] = computed

    if record["program"] == "Pet Center Expansion":
        capital_text = " ".join(
            str(record.get(key) or "")
            for key in ("proposed_use", "eligibility_and_restrictions", "permitted_use")
        ).casefold()
        precedent = max(
            record.get("published_amount_max") or 0,
            record.get("historical_award") or 0,
        )
        if precedent < 100000:
            warnings.append("Pet Center Expansion requires published funding or a documented award precedent of at least $100,000.")
        if not any(word in capital_text for word in ("capital", "trailer", "vehicle", "mobile center", "equipment")):
            record["disposition"] = "Verify"
            warnings.append("Mobile-center capital eligibility is not evidenced; disposition set to Verify.")

    return record, warnings
