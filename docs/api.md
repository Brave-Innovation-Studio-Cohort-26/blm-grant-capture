# API guide

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; no release version is declared) | Audience: API integrators and backend developers | Owner: API maintainer (individual/contact to be designated).

FastAPI exposes interactive documentation at `/docs` and OpenAPI JSON at `/openapi.json` when the service is running.

## Authentication and access

- `POST /api/auth/login` takes an email/password and sets HTTP-only session cookies. The JSON response contains the user ID and email, not session tokens.
- `GET /api/auth/me` returns the authenticated user ID, email, and current assurance level (`aal`).
- `GET /api/auth/mfa` returns the current assurance level and TOTP factor status.
- `POST /api/auth/mfa/enroll` begins TOTP enrollment and returns a QR code and setup secret. Treat the secret as sensitive; do not log or share it.
- `POST /api/auth/mfa/verify` verifies a six-digit TOTP code and upgrades the session to AAL2.
- `POST /api/auth/logout` clears the session cookies and returns `204 No Content`.
- `GET /api/health` checks database connectivity.
- `GET /api/cron/ingest` is not a user endpoint; it requires `Authorization: Bearer <CRON_SECRET>` and processes a bounded batch (default up to 5 messages).
- Other business endpoints require an authenticated session. Mutations also enforce the user's `viewer`, `contributor`, `grant_writer`, or `admin` role.

Example login:

```http
POST /api/auth/login
Content-Type: application/json

{
  "email": "staff@example.org",
  "password": "<sent securely; do not put real credentials in docs or logs>"
}
```

Successful response body:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "email": "staff@example.org"
}
```

The server also sets session cookies. Use a secure browser session; do not copy cookies into tickets or examples.

## Opportunities

`GET /api/opportunities` accepts `search`, `status`, `stage`, `limit`, and `offset`. Supported statuses are `needs_review`, `pending`, `approved`, `rejected`, `in_progress`, `completed`, and `expired`.

Example:

```http
GET /api/opportunities?search=children&status=needs_review&limit=1
```

Example response:

```json
{
  "items": [
    {
      "opportunity_id": 42,
      "title": "Community Health Grant",
      "funder": "Example Foundation",
      "deadline": "2027-03-15",
      "award_amount": "25000.00",
      "status": "needs_review",
      "created_at": "2026-11-17T15:00:00Z",
      "stage": 0,
      "outcome": "pending",
      "reviewed": false,
      "qualified": false,
      "program": "Brave Friends",
      "cycle": "2027",
      "timeline": null,
      "decision_process": null,
      "notes": null,
      "source": "email",
      "version": 1
    }
  ],
  "total": 1,
  "limit": 1,
  "offset": 0
}
```

`GET /api/opportunities/{id}` returns the opportunity with its current requirements and document metadata. Document metadata includes filenames; this endpoint is not a source-file download endpoint.

Pagination is offset-based. To fetch the second page of 25 records, request `GET /api/opportunities?limit=25&offset=25`. Use the response's `total`, `limit`, and `offset` values to determine whether another page exists. `/api/pipeline/grants` uses the same limit/offset pattern.

## Pipeline

- `GET /api/pipeline/me` returns the signed-in user's role and permission flags.
- `GET /api/pipeline/summary` accepts optional `program` and four-digit `cycle`.
- `GET /api/pipeline/grants` accepts stage, program, cycle, search, limit, and offset filters.
- `POST /api/pipeline/opportunities/{id}/transition` applies one forward stage transition.
- `POST /api/pipeline/opportunities/{id}/award` records the award-stage outcome.

Example fit confirmation from New Suspects to Prospects:

```http
POST /api/pipeline/opportunities/42/transition
Content-Type: application/json

{
  "to_stage": 1,
  "version": 1,
  "confirm_fit": true
}
```

Successful response:

```json
{
  "stage": 1,
  "version": 2,
  "status": "pending"
}
```

Qualification from Prospects requires `timeline`, `award_amount`, `deadline`, `decision_process`, and `"confirmed": true`. Grant writers can confirm fit and qualify; later stage transitions require contributor or higher. Stale versions return `409`; missing requirements or invalid transitions return `422`; insufficient role returns `403`.

## Applications and receipts

`GET /api/applications` accepts `opportunity_id`, `cycle`, `start_date`, `end_date`, `limit`, and `offset`. The response contains `items`, `total`, `limit`, and `offset`.

Create a cycle-specific application:

```http
POST /api/applications/opportunities/42
Content-Type: application/json

{
  "application_cycle": 2027,
  "requested_amount": 25000
}
```

Example response (`201 Created`):

```json
{
  "id": 18,
  "opportunity_id": 42,
  "application_cycle": 2027
}
```

Update preparation status with `PATCH /api/applications/{id}`:

```json
{
  "draft_status": "submitted",
  "requested_amount": 25000
}
```

`submitted` should only be recorded after the application was actually sent. The API records a date; it does not transmit the application or verify funder receipt.

Record a grant-writer decision with `POST /api/applications/{id}/decision`:

```json
{
  "outcome": "approved",
  "awarded_amount": 20000,
  "decision_at": "2027-05-01"
}
```

Record a payment with `POST /api/applications/{id}/receipts`:

```json
{
  "amount": 5000,
  "received_on": "2027-06-01",
  "note": "First installment"
}
```

Application creation and updates require contributor or higher. Decisions and receipts require grant writer or admin. A decision requires submission; approval requires an award amount; receipt totals cannot exceed the award.

## Mutation permission reference

All entries below require an authenticated user session unless stated otherwise. The API remains the enforcement boundary; hidden or disabled UI controls do not replace these checks.

| Mutation endpoint | Minimum role / credential | Notes |
| --- | --- | --- |
| `POST /api/auth/login` | No prior session | Organization Supabase credentials |
| `POST /api/auth/logout` | Authenticated user | Clears session |
| `POST /api/pipeline/opportunities` | Contributor | Adds a New Suspects opportunity |
| `POST /api/pipeline/opportunities/{id}/transition` | Grant writer for fit/qualification; contributor for later transitions | Stage rules and required fields also apply |
| `POST /api/pipeline/opportunities/{id}/award` | Grant writer | Records Won/Lost at Award Notification |
| `POST /api/pipeline/opportunities/{id}/details` | Contributor | Server accepts supported detail edits; current UI exposes a smaller subset |
| `POST /api/pipeline/tasks` | Contributor | Task requires title and due date |
| `POST /api/pipeline/tasks/{id}/update` | Contributor | Update task fields |
| `POST /api/pipeline/tasks/{id}/delete` | Contributor | Returns `204 No Content` |
| `POST /api/applications/opportunities/{id}` | Contributor | Creates a cycle-specific application |
| `PATCH /api/applications/{id}` | Contributor | Updates preparation status/requested amount |
| `POST /api/applications/{id}/decision` | Grant writer | Requires submitted application |
| `POST /api/applications/{id}/receipts` | Grant writer | Requires approved award and valid receipt amount/date |
| `POST /api/pipeline/roles` | Admin | `role: null` removes explicit role assignment (default becomes Viewer); an admin cannot remove their own admin role |
| `POST /api/pipeline/imports/legacy-backup` | Admin | One-time legacy backup import |
| `POST /api/ingestion-runs/run` | Admin | Runs the weekly jobs now (Grant Finder start and collect, then a bounded Gmail batch), the same as `GET /api/cron/weekly` |
| `POST /api/ingestion-runs/{message_id}/retry` | Admin | Only failed/dead-letter runs |
| `GET /api/cron/ingest` | Bearer `CRON_SECRET` | Service credential, not an end-user role; processes a bounded batch (default up to 5 messages) |
| `GET /api/cron/weekly` | Bearer `CRON_SECRET` | Service credential; starts the Grant Finder agent, collects finished agent runs, then runs a Gmail ingestion batch |
| `GET /api/cron/grant-finder/start`, `GET /api/cron/grant-finder/collect` | Bearer `CRON_SECRET` | Service credential; start one Grant Finder agent session / stage finished sessions as import previews |
| `GET /api/cron/application-links` | Bearer `CRON_SECRET` | Service credential; searches the web for the next batch of grants without a confirmed application link |

`GET /api/pipeline/roles` is also admin-only. `GET /api/ingestion-runs` and other business reads require authentication but are available to all application roles.


## Additional routes

The API also exposes the following routes. Their request and response schemas are available from the running service's OpenAPI document at `/openapi.json`.

| Method and path | Purpose |
| --- | --- |
| `GET /api/auth/mfa` | Read current TOTP factor status and session assurance level |
| `POST /api/auth/mfa/enroll` | Start TOTP enrollment |
| `POST /api/auth/mfa/verify` | Verify TOTP and establish an AAL2 session |
| `GET /api/pipeline/tasks` | List pipeline tasks |
| `POST /api/pipeline/tasks` | Create a pipeline task |
| `POST /api/pipeline/tasks/{id}/update` | Update a pipeline task |
| `POST /api/pipeline/tasks/{id}/delete` | Delete a pipeline task |
| `GET /api/pipeline/opportunities/{id}` | Read a pipeline opportunity detail |
| `GET /api/pipeline/opportunities/{id}/events` | Read opportunity lifecycle events |
| `GET /api/pipeline/audit-events` | Read audit events (subject to authorization) |
| `GET /api/pipeline/export.csv` | Export pipeline data as CSV |
| `GET /api/ingestion-runs/summary` | Read ingestion-run summary |
| `POST /api/grant-imports/preview` | Validate and preview an uploaded grant import batch |
| `POST /api/grant-imports/{batch_id}/commit` | Commit a previously previewed import batch |
| `GET /api/grant-imports` | List grant import batches |

The pipeline CSV export, audit-event read, and import endpoints have additional role and/or assurance requirements. Consult the generated OpenAPI schema and the route-level authorization implementation for the exact current contract. Never infer permission from a route's presence in this table.

## Reporting, ingestion, and common errors

- `GET /api/reports/portfolio` accepts optional `cycle`, `start_date`, and `end_date`. The date range filters using submitted date, or created date if not submitted.
- `GET /api/reports/portfolio.csv` applies the same filters and returns a CSV attachment.
- `GET /api/ingestion-runs?limit=20` lists recent runs for an authenticated user.
- `POST /api/ingestion-runs/run` requires admin role and runs the weekly jobs immediately: it starts the Grant Finder agent (skipped while a session is still running), collects finished agent runs as import previews, then processes a bounded Gmail batch. The dashboard's **Run ingestion now** button calls it. Each click can start a paid Grant Finder agent session. Messages are claimed row by row, so an overlapping cron run cannot process the same email twice.
- `POST /api/ingestion-runs/{message_id}/retry` requires admin role and only accepts `failed` or `dead_letter` runs.
- `GET /api/pipeline/roles` and `POST /api/pipeline/roles` provide admin-only role administration.
- `GET /api/cron/ingest` requires a bearer cron secret and processes a bounded batch (default up to 5 eligible messages, subject to the configured time budget).

Common responses:

| HTTP status | Meaning |
| --- | --- |
| 401 | Sign-in required or session invalid |
| 403 | Authenticated role is not permitted |
| 404 | Opportunity, application, or ingestion run not found |
| 409 | Duplicate cycle, stale grant version, or invalid current state |
| 422 | Missing/invalid input or a lifecycle gate not met |
| 503 | Required service configuration unavailable |

Representative error bodies:

**403 — role is insufficient**

```json
{
  "detail": {
    "code": "forbidden",
    "message": "Only a grant writer can confirm that an opportunity fits. Your role is viewer.",
    "fields": []
  }
}
```

**409 — stale grant version**

```json
{
  "detail": "This grant was changed by someone else. Reload and try again."
}
```

**422 — qualification gate not met**

```json
{
  "detail": {
    "code": "gate_not_met",
    "message": "Provide the timeline or cycle, amount, application due date, and decision process, and confirm they were verified.",
    "fields": ["deadline", "confirmed"]
  }
}
```

The `fields` array varies with the submitted data. Request-schema validation errors can use FastAPI's standard validation-error format instead of this lifecycle-gate shape.

Use the running service's OpenAPI document as the definitive schema reference; examples above are illustrative, not live records.


## Application workspace (new migration required)

All routes below require an authenticated session. Mutations enforce Grant Writer/Admin where noted. Apply `dashboard/supabase/migrations/20261211_application_workspace.sql` after existing migrations before enabling these endpoints.

- `GET /api/applications/{id}/workspace` — list documents, budget versions, submission records, correspondence, obligations and saved portal URL.
- `PATCH /api/applications/{id}/portal` — save an HTTPS funder portal URL for the application.
- `POST /api/applications/{id}/documents` — multipart upload fields `file` and optional `category`; allowed PDF, Office, CSV, TXT and image extensions, 15 MiB maximum.
- `GET /api/applications/{id}/documents/{document_id}/download` — download a document belonging to that application.
- `PUT /api/applications/{id}/budget` — save a new budget version with `line_items` (array of category/description/amount) and optional `narrative`. The budget total becomes the requested amount.
- `POST /api/applications/{id}/package` — create a retained ZIP package with manifest, latest budget and application documents.
- `POST /api/applications/{id}/submissions` — record an actual external submission. Requires `channel`, `destination`, timezone-aware `submitted_at`, explicit `attests_submitted: true`, and either a confirmation reference or evidence document. Optional `package_document_id` and `evidence_document_id` must belong to the same application. This endpoint records the human attestation and evidence; it does not send the application.
- `POST /api/applications/{id}/correspondence` — log incoming/outgoing funder correspondence and optional follow-up date/owner.
- `POST /api/applications/{id}/obligations` and `PATCH /api/applications/{id}/obligations/{obligation_id}` — create/update award obligations; creation requires an approved application.

The legacy `PATCH /api/applications/{id}` route no longer accepts `draft_status: submitted`; it returns HTTP 409 and directs clients to the submission-evidence workflow. CORS permits the workspace's PUT and DELETE methods in addition to existing methods.


## Organization profile, narrative drafts, and internal review

These routes require the application-content migration in `20261211_application_workspace.sql`.

- `GET /api/applications/organization-profile` — read reusable organization details and standard answers.
- `PUT /api/applications/organization-profile` — update the shared profile; Admin only.
- `GET /api/applications/{id}/narratives` — list immutable narrative versions.
- `PUT /api/applications/{id}/narratives` — create a new narrative version; Grant Writer/Admin.
- `GET /api/applications/{id}/review` — read review history.
- `POST /api/applications/{id}/review` — record `changes_requested` or `approved`; Admin only, and only while the application is in `internal_review`. The application creator cannot approve their own application.
- Moving an application to `ready_to_submit` now requires the latest review record to be approved. A new changes-requested review therefore blocks readiness until a subsequent approval is recorded.

Narrative data is stored as named JSON sections so funder-specific prompts can be assembled without overwriting previous versions. The browser print action can be used to create a PDF copy; it is not a completed funder-specific form.


## Application readiness checklist

- `GET /api/applications/{id}/readiness` — returns a per-field readiness checklist, blocker list, and latest narrative/budget/review versions. The endpoint is advisory and read-only: it does not change application status or submit an application. It currently checks organization legal name and mission, HTTPS portal URL, a non-empty positive budget, at least one supporting document, latest internal approval, and all six standard narrative sections. Funder-specific eligibility questions, signatures, and attachments still require a funder-specific checklist.
