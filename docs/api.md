# API guide

FastAPI exposes interactive documentation at `/docs` and OpenAPI JSON at `/openapi.json` when the service is running.

## Authentication and access

- `POST /api/auth/login` takes an email/password and sets HTTP-only session cookies. The JSON response contains the user ID and email, not session tokens.
- `GET /api/auth/me` returns the authenticated user ID and email.
- `POST /api/auth/logout` clears the session cookies and returns `204 No Content`.
- `GET /api/health` checks database connectivity.
- `GET /api/cron/ingest` is not a user endpoint; it requires `Authorization: Bearer <CRON_SECRET>`.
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

`GET /api/opportunities/{id}` returns the opportunity with `requirements` and `documents` arrays. Document responses contain metadata, including filenames; the API guide does not imply the dashboard can download the source files.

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

## Reporting, ingestion, and common errors

- `GET /api/reports/portfolio` accepts optional `cycle`, `start_date`, and `end_date`. The date range filters using submitted date, or created date if not submitted.
- `GET /api/reports/portfolio.csv` applies the same filters and returns a CSV attachment.
- `GET /api/ingestion-runs?limit=20` lists recent runs for an authenticated user.
- `POST /api/ingestion-runs/{message_id}/retry` requires admin role and only accepts `failed` or `dead_letter` runs.
- `GET /api/pipeline/roles` and `POST /api/pipeline/roles` provide admin-only role administration.
- `GET /api/cron/ingest` requires a bearer cron secret and processes at most one message.

Common responses:

| HTTP status | Meaning |
| --- | --- |
| 401 | Sign-in required or session invalid |
| 403 | Authenticated role is not permitted |
| 404 | Opportunity, application, or ingestion run not found |
| 409 | Duplicate cycle, stale grant version, or invalid current state |
| 422 | Missing/invalid input or a lifecycle gate not met |
| 503 | Required service configuration unavailable |

Use the running service's OpenAPI document as the definitive schema reference; examples above are illustrative, not live records.
