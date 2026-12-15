"""Authenticated bulk grant import: upload/preview first, explicit commit second."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

import pymupdf
from docx import Document as DocxDocument
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from openpyxl import load_workbook
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import AuthenticatedUser
from app.db.database import get_db, get_worker_session_factory
from app.db.models import GrantFinderRecord, GrantImportBatch, Opportunity, UserRole
from app.extraction.grant_finder_prompt import GRANT_FINDER_SYSTEM_INSTRUCTION, build_grant_finder_prompt
from app.extraction.grant_finder_schemas import GrantFinderExtractionResult
from app.extraction.grant_finder_validation import validate_grant_finder_record
from app.extraction.llm_extractor import generate_json
from app.opportunities.application_links import use_official_url
from app.opportunities.normalization import normalize_identity
from app.pipeline import rules
from app.pipeline.audit import record_audit

router = APIRouter(prefix="/grant-imports", tags=["grant imports"])
GRANT_FINDER_AGENT_PREFIX = "grant-finder-agent:"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".pdf", ".docx", ".xlsx", ".txt"}
CSV_FIELDS = {
    "title", "opportunity", "opportunity_title", "funder", "support_type", "program",
    "disposition", "disposition_reason", "next_action", "next_deadline",
    "full_proposal_deadline", "timing", "cycle", "proposed_use", "applicant_location",
    "project_location", "beneficiary_area", "applicant_route", "published_amount_min",
    "published_amount_max", "published_quantity", "historical_award", "suggested_ask",
    "required_step", "eligibility_and_restrictions", "official_url", "source_section",
    "evidence_text", "discovery_urls", "permitted_use", "lead_time", "frequency_limit",
    "fulfillment_terms", "event_date", "date_checked", "source_conflicts", "missing_fields",
    "requirements",
}


class CommitRequest(BaseModel):
    confirm: bool


def _worker() -> Session:
    try:
        return get_worker_session_factory()()
    except (RuntimeError, ValueError) as error:
        raise HTTPException(503, "Write access is not configured.") from error


def _require_contributor(db: Session, user: dict) -> None:
    try:
        user_id = uuid.UUID(user["id"])
    except (KeyError, ValueError) as error:
        raise HTTPException(401, "A valid organization session is required.") from error
    role = db.scalar(select(UserRole.role).where(UserRole.user_id == user_id))
    try:
        rules.require(role, "contributor", "import grant opportunities")
    except rules.GateError as error:
        raise HTTPException(403, error.message) from error


def _decode_json_fields(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("discovery_urls", "source_conflicts", "missing_fields", "requirements"):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            if value.strip().casefold() in {"unknown", "n/a", "na", "tbd", "not provided", "none", "null"}:
                row[key] = []
                continue
            try:
                row[key] = json.loads(value)
            except json.JSONDecodeError:
                if key in {"discovery_urls", "missing_fields"}:
                    row[key] = [part.strip() for part in value.replace("\n", ";").split(";") if part.strip()]
                else:
                    raise HTTPException(422, f"CSV/XLSX column {key} must contain valid JSON.")
    return row


def _csv_records(data: bytes) -> list[dict[str, Any]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(422, "CSV must be UTF-8 encoded.") from error
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(422, "CSV needs a header row.")
    normalized_headers = {re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_"): h for h in reader.fieldnames if h}
    if not any(key in normalized_headers for key in ("title", "opportunity", "opportunity_title")):
        raise HTTPException(422, "CSV needs a title, opportunity, or opportunity_title column.")
    records = []
    for line, source_row in enumerate(reader, start=2):
        row = {key: (source_row.get(original) or "").strip() or None for key, original in normalized_headers.items() if key in CSV_FIELDS}
        row["title"] = row.get("title") or row.get("opportunity") or row.get("opportunity_title")
        row.pop("opportunity", None)
        row.pop("opportunity_title", None)
        for key, default in {
            "disposition": "Verify", "timing": "Unknown", "discovery_urls": [],
            "source_conflicts": [], "missing_fields": [], "requirements": [],
        }.items():
            if not row.get(key):
                row[key] = default
        if not row.get("title"):
            raise HTTPException(422, f"CSV row {line} has no opportunity title.")
        records.append(_decode_json_fields(row))
    if not records:
        raise HTTPException(422, "CSV contains headers but no opportunity rows.")
    if len(records) > 500:
        raise HTTPException(413, "A single import is limited to 500 records.")
    return records


def _xlsx_records(data: bytes) -> list[dict[str, Any]]:
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        headers = [re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_") for value in next(rows, ())]
        if not headers or not any(h.lower() in {"title", "opportunity", "opportunity_title"} for h in headers):
            raise HTTPException(422, "The first worksheet needs a title or opportunity column.")
        records = []
        for line, values in enumerate(rows, start=2):
            source = {headers[i]: values[i] for i in range(min(len(headers), len(values))) if headers[i]}
            row = dict(source)
            row = {k: v.isoformat() if hasattr(v, "isoformat") else str(v).strip() if v is not None else None for k, v in row.items() if k in CSV_FIELDS}
            row["title"] = row.get("title") or row.get("opportunity") or row.get("opportunity_title")
            row.pop("opportunity", None)
            row.pop("opportunity_title", None)
            for key, default in {"disposition":"Verify","timing":"Unknown","discovery_urls":[],"source_conflicts":[],"missing_fields":[],"requirements":[]}.items():
                if not row.get(key):
                    row[key] = default
            if row.get("title"):
                records.append(_decode_json_fields(row))
        workbook.close()
        if not records:
            raise HTTPException(422, "The first worksheet contains no grant rows.")
        if len(records) > 500:
            raise HTTPException(413, "A single import is limited to 500 records.")
        return records
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(422, "Could not read the XLSX workbook.") from error


def _source_text(filename: str, data: bytes) -> str:
    suffix = "." + filename.rsplit(".", 1)[-1].lower()
    try:
        if suffix == ".pdf":
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                return "\n".join(page.get_text() for page in pdf).strip()
        if suffix == ".docx":
            document = DocxDocument(io.BytesIO(data))
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                parts.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
            return "\n".join(part for part in parts if part).strip()
        if suffix == ".txt":
            return data.decode("utf-8-sig")
    except Exception as error:
        raise HTTPException(422, "Could not extract text from the uploaded document.") from error
    raise HTTPException(415, "Unsupported file type.")


def _extract_records(filename: str, data: bytes) -> tuple[list[dict[str, Any]], str]:
    suffix = "." + filename.rsplit(".", 1)[-1].lower()
    if suffix == ".csv":
        return _csv_records(data), data.decode("utf-8-sig")
    if suffix == ".xlsx":
        return _xlsx_records(data), ""
    source_text = _source_text(filename, data)
    if not source_text.strip():
        raise HTTPException(422, "No selectable text was found. Scanned PDFs require OCR and cannot be imported yet.")
    try:
        result = generate_json(
            GRANT_FINDER_SYSTEM_INSTRUCTION,
            build_grant_finder_prompt(source_text, filename),
            GrantFinderExtractionResult,
        )
    except Exception as error:
        raise HTTPException(502, "The extraction provider could not structure this document. No records were imported.") from error
    return [record.model_dump(mode="json") for record in result.opportunities], source_text


def _merge_import_payload(
    previous: dict[str, Any], incoming: dict[str, Any], batch_id: int
) -> dict[str, Any]:
    """Retain prior values and preserve new source conflicts and provenance."""
    merged = dict(previous)
    old_urls = list(merged.get("discovery_urls") or [])
    merged["discovery_urls"] = list(dict.fromkeys(old_urls + list(incoming.get("discovery_urls") or [])))
    merged["source_import_batch_ids"] = list(dict.fromkeys(
        list(merged.get("source_import_batch_ids") or []) + [batch_id]
    ))

    conflicts = list(merged.get("source_conflicts") or [])
    for conflict in incoming.get("source_conflicts") or []:
        if conflict not in conflicts:
            conflicts.append(conflict)

    tracked_fields = (
        "official_url", "evidence_text", "published_amount_min", "published_amount_max",
        "published_quantity", "historical_award", "suggested_ask", "next_deadline",
        "full_proposal_deadline", "applicant_route", "eligibility_and_restrictions",
    )
    for field in tracked_fields:
        old_value = merged.get(field)
        new_value = incoming.get(field)
        if old_value is None and new_value is not None:
            merged[field] = new_value
        elif new_value is not None and old_value != new_value:
            source_urls = list(dict.fromkeys(
                ([merged.get("official_url")] if merged.get("official_url") else [])
                + list(merged.get("discovery_urls") or [])
                + ([incoming.get("official_url")] if incoming.get("official_url") else [])
                + list(incoming.get("discovery_urls") or [])
            ))
            conflict = {
                "field": field,
                "values": [str(old_value), str(new_value)],
                "source_urls": source_urls,
            }
            if conflict not in conflicts:
                conflicts.append(conflict)
    merged["source_conflicts"] = conflicts

    requirements = list(merged.get("requirements") or [])
    for requirement in incoming.get("requirements") or []:
        if requirement not in requirements:
            requirements.append(requirement)
    merged["requirements"] = requirements

    missing = set(merged.get("missing_fields") or []) | set(incoming.get("missing_fields") or [])
    for field in list(missing):
        if merged.get(field) is not None:
            missing.discard(field)
    merged["missing_fields"] = sorted(missing)
    if incoming.get("date_checked"):
        merged["date_checked"] = incoming["date_checked"]
    return merged


def _validated(records: list[dict[str, Any]], source_text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    accepted, rejected = [], []
    for index, raw in enumerate(records, start=1):
        record, warnings = validate_grant_finder_record(raw, source_text=source_text)
        if record is None:
            rejected.append({"row": index, "warnings": warnings})
        else:
            accepted.append({"row": index, "record": record, "warnings": warnings})
    if not accepted and not rejected:
        raise HTTPException(422, "No grant opportunities were extracted from this file.")
    return accepted, rejected


@router.post("/preview", status_code=201)
async def preview_import(
    user: AuthenticatedUser,
    upload: UploadFile = File(...),
) -> dict:
    filename = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Supported formats are CSV, PDF, DOCX, XLSX, and TXT.")
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(422, "The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Files are limited to 10 MB.")
    content_type = upload.content_type or "application/octet-stream"
    digest = hashlib.sha256(data).hexdigest()
    with _worker() as db:
        _require_contributor(db, user)
        existing = db.scalar(select(GrantImportBatch).where(GrantImportBatch.file_sha256 == digest))
        if existing is not None:
            if existing.status == "preview":
                return {
                    "batch_id": existing.id, "filename": existing.filename, "status": existing.status,
                    "accepted": len(existing.preview_records), "rejected": 0,
                    "records": [{"record": record, "warnings": []} for record in existing.preview_records],
                    "rejected_rows": [],
                    "message": "This file already has a saved preview. Review it and confirm to import.",
                }
            raise HTTPException(409, "This exact file has already been committed.")
    records, source_text = _extract_records(filename, data)
    accepted, rejected = _validated(records, source_text)
    if not accepted:
        detail = "; ".join(
            f"row {item['row']}: {', '.join(item['warnings'])}" for item in rejected
        ) or "No opportunities were extracted."
        raise HTTPException(422, "No rows passed validation; no import batch was saved. " + detail)
    with _worker() as db:
        _require_contributor(db, user)
        batch = GrantImportBatch(
            filename=filename, content_type=content_type, file_sha256=digest,
            source_file=data, status="preview",
            preview_records=[item["record"] for item in accepted],
            warnings=[{"row": item["row"], "warnings": item["warnings"]} for item in accepted] + rejected,
            created_by=str(user["id"]),
        )
        db.add(batch)
        db.commit()
        db.refresh(batch)
        return {
            "batch_id": batch.id, "filename": filename, "status": batch.status,
            "accepted": len(accepted), "rejected": len(rejected),
            "records": accepted, "rejected_rows": rejected,
            "message": "Preview saved. Confirm the import to write these records to the grants database.",
        }


@router.post("/{batch_id}/commit")
def commit_import(
    batch_id: int,
    body: CommitRequest,
    user: AuthenticatedUser,
) -> dict:
    if body.confirm is not True:
        raise HTTPException(422, "Explicit confirmation is required.")
    with _worker() as db:
        _require_contributor(db, user)
        batch = db.scalar(select(GrantImportBatch).where(GrantImportBatch.id == batch_id).with_for_update())
        if batch is None:
            raise HTTPException(404, "Import batch not found.")
        if batch.status == "committed":
            raise HTTPException(409, "This import batch has already been committed.")
        if batch.status != "preview":
            raise HTTPException(409, "This import batch is not ready to commit.")
        created = merged = 0
        imported_ids = []
        for payload in batch.preview_records:
            title = str(payload["title"]).strip()
            funder = (payload.get("funder") or "").strip() or None
            identity = "|".join((
                normalize_identity(title),
                normalize_identity(funder or ""),
                str(payload.get("cycle") or "").strip().casefold(),
                str(payload.get("support_type") or "").strip().casefold(),
                str(payload.get("program") or "").strip().casefold(),
            ))
            existing = db.scalar(select(GrantFinderRecord).where(GrantFinderRecord.identity_key == identity))
            if existing is not None:
                # Preserve canonical decisions while retaining every source discovery URL.
                previous_payload = dict(existing.payload or {})
                existing.payload = _merge_import_payload(previous_payload, payload, batch.id)
                opportunity = db.get(Opportunity, existing.opportunity_id)
                if opportunity is not None:
                    use_official_url(db, opportunity, payload.get("official_url"))
                imported_ids.append(existing.opportunity_id)
                merged += 1
                continue
            program_map = {
                "Brave Friends Adventures": "Brave Friends",
                "Brayden's Books": "Brayden’s Books",
                "Organization-wide support": "General/Other",
            }
            dashboard_program = program_map.get(payload.get("program"), payload.get("program"))
            title_identity = normalize_identity(title)
            funder_condition = (
                Opportunity.funder.is_(None)
                if not funder
                else func.lower(func.regexp_replace(func.trim(Opportunity.funder), r"\s+", " ", "g"))
                == normalize_identity(funder)
            )
            opportunity = db.scalar(select(Opportunity).where(
                func.lower(func.regexp_replace(func.trim(Opportunity.title), r"\s+", " ", "g")) == title_identity,
                funder_condition,
                Opportunity.support_type == payload.get("support_type", "other"),
                Opportunity.program == dashboard_program,
                Opportunity.cycle.is_not_distinct_from(str(payload.get("cycle") or "")[:4] or None),
            ).order_by(Opportunity.opportunity_id).limit(1))
            if opportunity is None:
                opportunity = Opportunity(
                    title=title[:200], funder=funder,
                    support_type=payload.get("support_type", "cash_grant"),
                    deadline=date.fromisoformat(payload["next_deadline"] or payload["full_proposal_deadline"]) if (payload.get("next_deadline") or payload.get("full_proposal_deadline")) else None,
                    award_amount=payload.get("published_amount_max"),
                    status="needs_review", stage=0, outcome="pending", reviewed=False,
                    qualified=False, program=dashboard_program if dashboard_program in rules.PROGRAMS else "General/Other",
                    cycle=str(payload.get("cycle") or "")[:4] or None,
                    source=f"Bulk import: {batch.filename}",
                )
                db.add(opportunity)
                db.flush()
                record_audit(
                    db, entity_type="opportunity", entity_id=opportunity.opportunity_id,
                    action="bulk_import_create", actor=user, before=None,
                    after={
                        "title": opportunity.title, "funder": opportunity.funder,
                        "support_type": opportunity.support_type, "program": opportunity.program,
                        "cycle": opportunity.cycle, "source": opportunity.source,
                    },
                )
                created += 1
            else:
                merged += 1
                # Do not overwrite existing deadlines, amounts, notes, status, or decisions.
                if opportunity.funder is None and funder:
                    opportunity.funder = funder
            use_official_url(db, opportunity, payload.get("official_url"))
            record = GrantFinderRecord(
                import_batch_id=batch.id,
                opportunity_id=opportunity.opportunity_id,
                identity_key=identity,
                payload=payload,
            )
            db.add(record)
            db.flush()
            imported_ids.append(opportunity.opportunity_id)
        batch.status = "committed"
        batch.committed_at = datetime.now(timezone.utc)
        record_audit(
            db, entity_type="grant_import_batch", entity_id=batch.id, action="bulk_import_commit",
            actor=user, before={"status":"preview"},
            after={"status":"committed","created":created,"merged":merged,"opportunity_ids":imported_ids},
        )
        db.commit()
        return {
            "batch_id": batch.id, "status": batch.status,
            "created": created, "merged": merged, "opportunity_ids": imported_ids,
        }


@router.get("")
def list_imports(user: AuthenticatedUser, db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(
            GrantImportBatch.id,
            GrantImportBatch.filename,
            GrantImportBatch.status,
            GrantImportBatch.created_at,
            GrantImportBatch.preview_records,
            GrantImportBatch.created_by,
        )
        .order_by(GrantImportBatch.created_at.desc())
        .limit(50)
    ).all()
    return {"items": [
        {"id": row.id, "filename": row.filename, "status": row.status,
         "created_at": row.created_at, "record_count": len(row.preview_records),
         "source": _batch_source(row.created_by)}
        for row in rows
    ]}


def _batch_source(created_by: str) -> str:
    return "grant_finder_agent" if created_by.startswith(GRANT_FINDER_AGENT_PREFIX) else "upload"


@router.get("/{batch_id}")
def get_import(batch_id: int, user: AuthenticatedUser, db: Session = Depends(get_db)) -> dict:
    """Load a saved preview so it can be reviewed and confirmed later."""
    batch = db.execute(
        select(
            GrantImportBatch.id, GrantImportBatch.filename, GrantImportBatch.status,
            GrantImportBatch.preview_records, GrantImportBatch.warnings,
            GrantImportBatch.created_by, GrantImportBatch.created_at,
        ).where(GrantImportBatch.id == batch_id)
    ).one_or_none()
    if batch is None:
        raise HTTPException(404, "Import batch not found.")
    # Previews store accepted-row warnings first, in record order, then rejected rows.
    preview = list(batch.preview_records or [])
    stored = [item for item in batch.warnings or [] if isinstance(item, dict)]
    accepted_warnings, rejected_rows = stored[:len(preview)], stored[len(preview):]
    records = []
    for index, record in enumerate(preview):
        entry = accepted_warnings[index] if index < len(accepted_warnings) else {}
        records.append({"row": entry.get("row"), "record": record, "warnings": entry.get("warnings") or []})
    return {
        "batch_id": batch.id, "filename": batch.filename, "status": batch.status,
        "source": _batch_source(batch.created_by), "created_at": batch.created_at,
        "accepted": len(records), "rejected": len(rejected_rows),
        "records": records, "rejected_rows": rejected_rows,
    }
