# Architecture

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; no release version is declared) | Audience: developers and technical reviewers | Owner: application/technical owner (individual/contact to be designated).

```mermaid
flowchart LR
    Gmail[Gmail label] --> Ingestion[Gmail ingestion]
    Ingestion --> Storage[Supabase object storage]
    Ingestion --> Extract[PDF and text extraction]
    Extract --> LLM[Claude, Gemini or Ollama]
    LLM --> Validate[Schema and lifecycle validation]
    Validate --> PostgreSQL[(Supabase PostgreSQL)]
    PostgreSQL --> API[FastAPI API]
    API --> Dashboard[Static browser dashboard]
    SupabaseAuth[Supabase Auth] --> API
```

## Runtime components

- `dashboard/app/main.py` creates FastAPI, registers API routers, configures CORS, and serves `dashboard/public`.
- `dashboard/app/ingestion/` reads Gmail messages and attachments.
- `dashboard/app/extraction/` extracts document text and normalizes source data through an LLM.
- `dashboard/app/orchestration/` claims work and applies ingestion retry policy.
- `dashboard/app/db/` contains SQLAlchemy configuration and persistence models.
- `dashboard/app/pipeline/` enforces lifecycle gates and role rules.
- `dashboard/app/api/` exposes health, auth, opportunity, pipeline, application, report, and cron routes.
- `dashboard/public/` contains the static browser dashboard.

## Data flow

1. A scheduled cron request or direct worker invocation claims and processes a bounded batch (default up to 5 messages) within a configurable time budget.
2. The original message and attachments are stored.
3. Attachment text is extracted and combined with email text.
4. The configured LLM extracts and normalizes grant fields.
5. Validation rejects malformed values before persistence.
6. Compatible records are merged with existing opportunities.
7. Users review and advance grants through the lifecycle.

## Trust boundaries and credentials

- The browser communicates with FastAPI over HTTP(S); it does not connect directly to PostgreSQL.
- Supabase Auth authenticates individual users. The backend validates session cookies and enforces each user's application role.
- `API_DATABASE_URL` connects as `grants_api`, which has read-only application-table permissions. `WORKER_DATABASE_URL` connects as `grants_app`, which is used for writes and worker operations. Keep both database URLs server-side.
- Gmail OAuth refresh credentials, LLM provider keys, Supabase Storage S3 credentials, and `CRON_SECRET` are also server-side secrets.
- Opportunity email and attachment text may be sent to the configured LLM provider for extraction. Use only provider configuration and data handling approved by the organization.

## Reliability notes

The retry policy starts at 60 seconds and doubles, with a one-hour cap. The current five-attempt limit means a failed run retries after 60, 120, 240, and 480 seconds; it moves to `dead_letter` after the fifth failed attempt. Each worker invocation processes up to `GMAIL_BATCH_SIZE` messages (default 5) and stops starting new messages after `GMAIL_BATCH_TIME_BUDGET_SECONDS` (default 240 seconds). The repository schedule runs weekly on Mondays at 07:00 UTC. Production sets `GMAIL_BATCH_SIZE=20` and `GMAIL_BATCH_TIME_BUDGET_SECONDS=270` so one weekly run can clear a typical week of labelled alerts; anything left over is picked up the following Monday. One in-flight message is not preempted when the time budget expires; provider request timeouts and the host's hard execution limit still apply. Schedule activation and actual deployment capacity must be verified in the hosting environment.
