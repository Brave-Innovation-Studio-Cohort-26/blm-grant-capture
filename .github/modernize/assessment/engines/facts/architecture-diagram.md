# Grant Capture Architecture

The active implementation is `dashboard_2`, deployed through Vercel and
backed by Supabase.

## Application architecture

```mermaid
flowchart TD
    Gmail["Gmail grant alerts"]
    Cron["Vercel Cron"]
    Handler["Authenticated bounded FastAPI handler"]
    Extract["Parse, extract, and validate one message"]
    Gemini["Gemini API"]
    Storage[("Private Supabase Storage")]
    DB[("Supabase PostgreSQL")]
    Auth["Supabase Auth"]
    API["Authenticated FastAPI read API"]
    Browser["Vercel dashboard"]

    Cron --> Handler
    Gmail --> Handler
    Handler --> Extract
    Extract <--> Gemini
    Handler --> Storage
    Handler -->|"grants_app writes"| DB
    Browser --> Auth
    Browser --> API
    API -->|"grants_api reads"| DB
```

The dashboard and API run from the `dashboard_2` Vercel project. Cron work is
authenticated and bounded to one message per invocation, with status and
idempotency managed through `grants.ingestion_runs`. The browser does not
connect directly to Postgres or Storage.

## Component inventory

| Component | Location | Responsibility |
| --- | --- | --- |
| Vercel configuration | `dashboard_2/vercel.json` | Function limits and daily ingestion schedule |
| Dashboard | `dashboard_2/public/` | Static user interface and authenticated API requests |
| API routes | `dashboard_2/app/api/` | Health, authentication, opportunity reads, and Cron ingestion |
| Processing | `dashboard_2/app/ingestion/`, `app/extraction/`, `app/orchestration/` | Gmail retrieval, source handling, extraction, validation, and processing |
| Database access | `dashboard_2/app/db/` | Role-separated connections and SQLAlchemy models |
| Storage adapter | `dashboard_2/app/ingestion/storage.py` | Private Supabase S3-compatible storage |
| Supabase schema | `dashboard_2/supabase/schema.sql` | Grants data, operational run state, roles, and privileges |

`grant-pipeline/` is legacy source retained for reference; it is not deployed.
See the [Vercel and Supabase deployment guide](../../../../docs/vercel-supabase-deployment.md)
and [`dashboard_2/README.md`](../../../../dashboard_2/README.md) for the
supported setup.
