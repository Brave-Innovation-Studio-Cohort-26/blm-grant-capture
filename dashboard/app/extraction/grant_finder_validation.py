"""Deterministic validation for Grant Finder CSV and document imports."""
from __future__ import annotations
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from pydantic import ValidationError
from app.extraction.grant_finder_schemas import GrantFinderOpportunity

EASTERN = ZoneInfo("America/New_York")
UNKNOWN_VALUES = {"", "unknown", "n/a", "na", "tbd", "not provided", "none", "null"}
MATERIAL_FIELDS = ("applicant_route", "applicant_location", "project_location", "beneficiary_area", "eligibility_and_restrictions", "official_url", "evidence_text")
NULLABLE_FIELDS = (
    "funder", "disposition_reason", "next_action", "next_deadline", "full_proposal_deadline",
    "cycle", "proposed_use", "applicant_location", "project_location", "beneficiary_area",
    "applicant_route", "published_amount_min", "published_amount_max", "published_quantity",
    "historical_award", "suggested_ask", "required_step", "eligibility_and_restrictions",
    "official_url", "source_section", "evidence_text", "permitted_use", "lead_time",
    "frequency_limit", "fulfillment_terms", "event_date", "date_checked",
)

def eastern_today() -> date:
    return datetime.now(EASTERN).date()

def parse_iso_date(value: Any, field: str) -> tuple[str | None, str | None]:
    if value is None or str(value).strip() == "":
        return None, None
    raw = str(value).strip()
    if raw.casefold() in UNKNOWN_VALUES or raw.casefold() == "rolling":
        return None, None
    try:
        return date.fromisoformat(raw).isoformat(), None
    except ValueError:
        try:
            return datetime.fromisoformat(raw).date().isoformat(), None
        except ValueError:
            try:
                return datetime.strptime(raw, "%m/%d/%Y").date().isoformat(), None
            except ValueError:
                return None, f"{field} is not a valid date; use YYYY-MM-DD."

def _amount(value: Any, field: str) -> tuple[float | None, str | None]:
    if value is None or str(value).strip().casefold() in UNKNOWN_VALUES:
        return None, None
    try:
        amount = Decimal(str(value).strip().replace("$", "").replace(",", "").replace("USD", "").strip())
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

def _structured(items: Any, wrap) -> Any:
    """Accept plain text where the contract wants an object; leave other shapes to the model."""
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, list):
        return items
    return [
        wrap(item.strip()) if isinstance(item, str) else item
        for item in items
        if not (isinstance(item, str) and item.strip().casefold() in UNKNOWN_VALUES)
    ]


def validate_grant_finder_record(raw: dict[str, Any], *, source_text: str = "", as_of: date | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    warnings: list[str] = []
    payload = dict(raw)
    for field in NULLABLE_FIELDS:
        value = payload.get(field)
        if isinstance(value, str) and value.strip().casefold() in UNKNOWN_VALUES:
            payload[field] = None
    # Plain text carries no quote, so it is kept as a requirement without evidence
    # and the checks below send the record to human review.
    payload["requirements"] = _structured(
        payload.get("requirements"), lambda text: {"description": text, "evidence_text": None}
    )
    payload["source_conflicts"] = _structured(
        payload.get("source_conflicts"), lambda text: {"field": "unspecified", "values": [text], "source_urls": []}
    )
    supplied_missing = list(payload.get("missing_fields") or [])
    support_value = str(payload.get("support_type") or "").strip().casefold().replace("-", "_").replace(" ", "_")
    support_aliases = {
        "cash": "cash_grant", "grant": "cash_grant", "cash_grant": "cash_grant",
        "in_kind": "in_kind_donation", "in_kind_donation": "in_kind_donation",
        "donation": "in_kind_donation", "in_kind_gift": "in_kind_donation",
        "sponsor": "sponsorship", "sponsorship": "sponsorship", "other": "other",
    }
    if support_value in support_aliases:
        payload["support_type"] = support_aliases[support_value]
    program_value = str(payload.get("program") or "").strip().casefold()
    program_aliases = {
        "brave pets": "Brave Pets",
        "brave friends": "Brave Friends Adventures",
        "brave friends adventures": "Brave Friends Adventures",
        "brayden's books": "Brayden's Books",
        "brayden’s books": "Brayden's Books",
        "general/other": "Organization-wide support",
        "organization wide support": "Organization-wide support",
        "organization-wide support": "Organization-wide support",
        "pet center expansion": "Pet Center Expansion",
    }
    if program_value in program_aliases:
        payload["program"] = program_aliases[program_value]
    disposition_value = str(payload.get("disposition") or "").strip().casefold().replace("_", " ")
    disposition_aliases = {
        "ready for review": "Ready for review",
        "verify": "Verify",
        "partner or invitation needed": "Partner or invitation needed",
        "monitor": "Monitor",
        "exclude": "Exclude",
    }
    if disposition_value in disposition_aliases:
        payload["disposition"] = disposition_aliases[disposition_value]
    timing_value = str(payload.get("timing") or "").strip().casefold()
    timing_aliases = {"urgent": "Urgent", "main window": "Main window", "rolling": "Rolling", "monitor": "Monitor", "unknown": "Unknown"}
    if timing_value in timing_aliases:
        payload["timing"] = timing_aliases[timing_value]
    if not payload.get("support_type") or str(payload.get("support_type")).strip().casefold() in UNKNOWN_VALUES:
        payload["support_type"] = "other"
        supplied_missing.append("support_type")
        payload["disposition"] = "Verify"
    if not payload.get("program") or str(payload.get("program")).strip().casefold() in UNKNOWN_VALUES:
        payload["program"] = "Organization-wide support"
        supplied_missing.append("program")
        payload["disposition"] = "Verify"
    if not payload.get("timing") or str(payload.get("timing")).strip().casefold() in UNKNOWN_VALUES:
        payload["timing"] = "Unknown"
        supplied_missing.append("timing")
    if not payload.get("disposition") or str(payload.get("disposition")).strip().casefold() in UNKNOWN_VALUES:
        payload["disposition"] = "Verify"
        payload["disposition_reason"] = "No disposition was supplied; human review is required."
        payload["next_action"] = "Review eligibility, timing, and official source evidence."
        supplied_missing.append("disposition")
    if not payload.get("disposition_reason"):
        payload["disposition_reason"] = "Reason not supplied; confirm the screening rationale."
        supplied_missing.append("disposition_reason")
    if not payload.get("next_action"):
        payload["next_action"] = "Review eligibility, timing, and official source evidence."
        supplied_missing.append("next_action")
    if not payload.get("date_checked"):
        payload["date_checked"] = eastern_today().isoformat()
    payload["missing_fields"] = supplied_missing
    for field in ("next_deadline", "full_proposal_deadline", "event_date", "date_checked"):
        value = payload.get(field)
        if field in {"next_deadline", "full_proposal_deadline"} and isinstance(value, str) and value.strip().casefold() == "rolling":
            payload[field] = None
            payload["timing"] = "Rolling"
            continue
        parsed, warning = parse_iso_date(value, field)
        payload[field] = parsed
        if warning:
            warnings.append(warning)
    for field in ("published_amount_min", "published_amount_max", "historical_award", "suggested_ask"):
        amount, warning = _amount(payload.get(field), field)
        payload[field] = amount
        if warning:
            warnings.append(warning)
    if payload.get("published_amount_min") is not None and payload.get("published_amount_max") is not None and payload["published_amount_min"] > payload["published_amount_max"]:
        warnings.append("published_amount_min cannot exceed published_amount_max.")
    if payload.get("official_url") and not _valid_url(str(payload["official_url"])):
        warnings.append("official_url must be an absolute HTTP or HTTPS URL.")
    urls = payload.get("discovery_urls") or []
    if isinstance(urls, str) and urls.strip().casefold() in UNKNOWN_VALUES:
        urls = []
    if isinstance(urls, str):
        try:
            urls = json.loads(urls)
        except Exception:
            urls = [part.strip() for part in urls.replace("\n", ";").split(";") if part.strip()]
    payload["discovery_urls"] = urls
    if any(not _valid_url(str(url)) for url in urls):
        warnings.append("Every discovery URL must be an absolute HTTP or HTTPS URL.")
    for conflict in payload.get("source_conflicts") or []:
        if isinstance(conflict, dict) and any(
            not _valid_url(str(url)) for url in conflict.get("source_urls") or []
        ):
            warnings.append("Every source-conflict URL must be an absolute HTTP or HTTPS URL.")
    for field in NULLABLE_FIELDS:
        payload.setdefault(field, None)
    for field, default in (("discovery_urls", []), ("source_conflicts", []), ("missing_fields", []), ("requirements", [])):
        if not payload.get(field):
            payload[field] = default
    if not payload.get("disposition"):
        payload["disposition"] = "Verify"
        payload["disposition_reason"] = payload.get("disposition_reason") or "No disposition supplied; human verification is required."
        payload["next_action"] = payload.get("next_action") or "Review eligibility, timing, and official source evidence."
        warnings.append("Disposition defaulted to Verify.")
    if warnings:
        return None, warnings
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
    if record["disposition"] == "Ready for review" and {"official_url", "applicant_route", "eligibility_and_restrictions", "evidence_text", "support_type", "program"} & missing:
        record["disposition"] = "Verify"
        record["disposition_reason"] = ((record.get("disposition_reason") or "").strip() + " Downgraded to Verify because a material eligibility or application-route fact is missing.").strip()
        warnings.append("Ready for review was downgraded to Verify because material facts are missing.")
    def normalize_quote(value: str) -> str:
        return " ".join(value.split()).casefold()

    evidence = record.get("evidence_text")
    if evidence and source_text:
        if normalize_quote(evidence) not in normalize_quote(source_text):
            record["evidence_text"] = None
            record["missing_fields"] = sorted(set(record["missing_fields"]) | {"evidence_text"})
            if record["disposition"] == "Ready for review":
                record["disposition"] = "Verify"
                record["disposition_reason"] = (
                    (record.get("disposition_reason") or "").strip()
                    + " Downgraded to Verify because the supporting quote could not be verified in the uploaded source."
                ).strip()
            warnings.append("Evidence quote was not found verbatim in the uploaded source.")
    elif evidence and not source_text:
        record["missing_fields"] = sorted(set(record["missing_fields"]) | {"evidence_text"})
        warnings.append("Evidence could not be checked against source text.")
        if record["disposition"] == "Ready for review":
            record["disposition"] = "Verify"
            record["disposition_reason"] = (
                (record.get("disposition_reason") or "").strip()
                + " Downgraded to Verify because the uploaded spreadsheet did not provide source text for evidence verification."
            ).strip()
    requirement_evidence_missing = False
    for requirement in record.get("requirements") or []:
        quote = requirement.get("evidence_text")
        if not quote:
            requirement_evidence_missing = True
            continue
        if not source_text or normalize_quote(quote) not in normalize_quote(source_text):
            requirement["evidence_text"] = None
            requirement_evidence_missing = True
            warnings.append("A requirement evidence quote could not be verified in the uploaded source.")
    if requirement_evidence_missing:
        record["missing_fields"] = sorted(set(record["missing_fields"]) | {"requirements_evidence"})
        if record["disposition"] == "Ready for review":
            record["disposition"] = "Verify"
            record["disposition_reason"] = (
                (record.get("disposition_reason") or "").strip()
                + " Downgraded to Verify because requirement-level evidence is incomplete or unverified."
            ).strip()
    if record["disposition"] == "Exclude" and ({"evidence_text", "requirements_evidence"} & set(record["missing_fields"])):
        record["disposition"] = "Verify"
        record["disposition_reason"] = (
            (record.get("disposition_reason") or "").strip()
            + " Downgraded to Verify because an exclusion rule was not supported by verifiable source evidence."
        ).strip()
        warnings.append("Exclude was downgraded to Verify because the exclusion evidence could not be verified.")
    deadline = record.get("next_deadline")
    if deadline and record.get("timing") not in {"Rolling", "Monitor"}:
        days = (date.fromisoformat(deadline) - (as_of or eastern_today())).days
        record["timing"] = "Urgent" if 0 <= days <= 30 else "Main window" if 31 <= days <= 180 else "Unknown"
    if record["program"] == "Pet Center Expansion":
        capital_text = " ".join(str(record.get(key) or "") for key in ("proposed_use", "eligibility_and_restrictions", "permitted_use")).casefold()
        precedent = max(record.get("published_amount_max") or 0, record.get("historical_award") or 0)
        if precedent < 100000:
            record["disposition"] = "Verify"
            warnings.append("Pet Center Expansion requires published funding or a documented award precedent of at least $100,000; disposition set to Verify.")
        if not any(word in capital_text for word in ("capital", "trailer", "vehicle", "mobile center", "equipment")):
            record["disposition"] = "Verify"
            warnings.append("Mobile-center capital eligibility is not evidenced; disposition set to Verify.")
    return record, warnings
