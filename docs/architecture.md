# Architecture

```mermaid
flowchart LR
    Gmail[Gmail label] --> Ingestion[Gmail ingestion]
    Ingestion --> Storage[Supabase object storage]
    Ingestion --> Extract[PDF and text extraction]
    Extract --> LLM[Gemini or Ollama]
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

1. A scheduled cron request or direct worker invocation claims one eligible Gmail message.
2. The original message and attachments are stored.
3. Attachment text is extracted and combined with email text.
4. The configured LLM extracts and normalizes grant fields.
5. Validation rejects malformed values before persistence.
6. Compatible records are merged with existing opportunities.
7. Users review and advance grants through the lifecycle.

## Reliability notes

Failed ingestion runs use delays starting at 60 seconds and grow exponentially to a one-hour maximum. After five attempts, a run moves to `dead_letter`. The worker claims one message per invocation. The retry endpoint requires an administrator.
