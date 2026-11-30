# Bulk grant import

> **Document control** — Last verified: 2026-11-25 | Applicable revision: `feat/grant-finder-prompt-contract` | Audience: dashboard contributors and administrators | Owner: application maintainer (named contact to be designated).

## What it does

The dashboard's **Import grant opportunities** panel accepts CSV, XLSX, PDF, DOCX, and TXT files. It uses a two-step workflow:

1. Upload and preview. The server validates the file, stores the original bytes and normalized preview in Supabase, and returns accepted rows and rejected-row warnings.
2. Confirm and save. A contributor or higher role explicitly commits the preview. The server creates or links canonical opportunities in `grants.opportunities` and stores the complete Grant Finder record in `grants.grant_finder_records`.

The raw source file is stored in `grants.grant_import_batches.source_file` (PostgreSQL BYTEA), so CSV contents and uploaded documents are retained in Supabase Database. This is separate from the private Supabase Storage bucket used by email ingestion.

## Supported files

| Format | Behavior |
|---|---|
| CSV | One opportunity per row. Rows are mapped by header name. |
| XLSX | Reads the first worksheet; one opportunity per row. |
| PDF | Extracts selectable text and uses the configured LLM provider to structure records. |
| DOCX | Extracts paragraphs and tables, then structures records with the configured LLM provider. |
| TXT | Extracts text and structures records with the configured LLM provider. |

Scanned/image-only PDFs are not supported yet because OCR is not configured. PDF imports require selectable text. File size is limited to 10 MB and imports to 500 records. CSV/XLSX should contain a `title`, `opportunity`, or `opportunity_title` column.

PDF, DOCX, and TXT content is sent to the configured extraction provider to structure opportunities. Upload only public or otherwise approved source documents; provider data handling follows the configured provider's terms and project policy. CSV and XLSX parsing is deterministic and does not call the LLM.

## CSV columns

The importer recognizes the Grant Finder fields below (column names are case-insensitive; spaces and punctuation are normalized to underscores):

`title`, `funder`, `support_type`, `program`, `disposition`, `disposition_reason`, `next_action`, `next_deadline`, `full_proposal_deadline`, `timing`, `cycle`, `proposed_use`, `applicant_location`, `project_location`, `beneficiary_area`, `applicant_route`, `published_amount_min`, `published_amount_max`, `published_quantity`, `historical_award`, `suggested_ask`, `required_step`, `eligibility_and_restrictions`, `official_url`, `source_section`, `evidence_text`, `discovery_urls`, `permitted_use`, `lead_time`, `frequency_limit`, `fulfillment_terms`, `event_date`, `date_checked`, `source_conflicts`, `missing_fields`, `requirements`.

Use ISO dates (`YYYY-MM-DD`) where possible. Currency symbols and thousands separators are accepted for amount fields. JSON arrays/objects should be JSON encoded in their cells; discovery URLs and missing fields can also be semicolon-separated. Unknown fields may be left blank or entered as `Unknown`, `N/A`, or `TBD`.

Classification values are normalized from common spellings:
- `support_type`: `cash_grant`, `in_kind_donation`, `sponsorship`, or `other`. If missing, it becomes `other` and the record is routed to Verify.
- `program`: `Brave Pets`, `Brayden's Books`, `Brave Friends Adventures`, `Organization-wide support`, or `Pet Center Expansion`.
- `disposition`: `Ready for review`, `Verify`, `Partner or invitation needed`, `Monitor`, or `Exclude`.
- `timing`: `Urgent`, `Main window`, `Rolling`, `Monitor`, or `Unknown`.

Missing dispositions default to **Verify**, never Ready for review.

Use the [Grant Finder CSV import template](templates/grant-finder-import-template.csv) as a header-only starting point.

A minimal file:

```csv
title,funder,support_type,program,disposition,next_action,official_url,published_amount_max
Pediatric Family Support Fund,Example Foundation,cash_grant,Brave Pets,Verify,Confirm hospital partner,https://example.org/grants,25000
```

## Data safety and deduplication

- Upload and commit endpoints require a signed-in contributor, grant writer, or admin.
- The server checks authorization before invoking an LLM.
- The original file and preview are stored before commit; no opportunity is written until explicit confirmation.
- Duplicate file hashes are rejected.
- Opportunity identity includes normalized title, funder, cycle, support type, and program. Repeated source URLs are merged into the existing Grant Finder record.
- Existing pipeline stage, outcome, deadline, amount, notes, and human decisions are not overwritten during merge.
- New canonical opportunities start at **New Suspects** with **Needs review** status.
- Invalid records are rejected with row-level warnings. Ready for review is downgraded when official eligibility, application route, or supporting evidence is missing.
- Pet Center Expansion records without the $100,000 precedent threshold or mobile-capital evidence are routed to Verify.
- No application is submitted and no funder is contacted.

## Supabase deployment

Apply `dashboard/supabase/migrations/20261125_grant_finder_imports.sql` to the existing Supabase project using the database owner role, after the existing grants schema/bootstrap has created `grants_app` and `grants_api`. The migration is additive and creates only the two import tables and their indexes, grants, and RLS policies.

The API connects using the existing `API_DATABASE_URL` / `WORKER_DATABASE_URL` settings. The `grants_app` role needs SELECT/INSERT/UPDATE on the import tables and sequence usage; `grants_api` needs SELECT for the import history view. Do not expose database credentials or the raw source-file BYTEA column through browser endpoints.

Install updated Python dependencies from `dashboard/requirements.txt` and redeploy the API before using the import panel.

## Verification checklist

- [ ] Apply the Supabase migration.
- [ ] Install updated dependencies and restart/redeploy the API.
- [ ] Sign in as a contributor.
- [ ] Preview a test CSV and verify row warnings.
- [ ] Commit the test import and verify `grants.opportunities`, `grants.grant_import_batches`, and `grants.grant_finder_records`.
- [ ] Upload the exact same file again and confirm duplicate protection.
- [ ] Test a text-based PDF and a scanned PDF (the latter should be rejected with an OCR limitation message).
- [ ] Confirm viewer role cannot upload or commit.
- [ ] Verify existing pipeline decisions and notes remain unchanged after a duplicate import.
