# API guide

FastAPI provides interactive documentation at `/docs` and OpenAPI JSON at `/openapi.json`.

## Authentication

- `POST /api/auth/login` exchanges email/password credentials for secure HTTP-only session cookies.
- `GET /api/auth/me` verifies the current session.
- `POST /api/auth/logout` removes the session cookies.

## Core endpoints

| Area | Examples |
| --- | --- |
| Health | `GET /api/health` |
| Opportunities | `GET /api/opportunities`, `GET /api/opportunities/{id}` |
| Pipeline | `GET /api/pipeline/summary`, `GET /api/pipeline/grants`, `POST /api/pipeline/opportunities/{id}/transition` |
| Applications | `GET /api/applications`, `POST /api/applications/opportunities/{id}`, `PATCH /api/applications/{id}` |
| Reporting | `GET /api/reports/portfolio`, `GET /api/reports/portfolio.csv` |
| Ingestion | `GET /api/ingestion-runs`, `POST /api/ingestion-runs/{message_id}/retry` |
| Scheduled ingestion | `GET /api/cron/ingest` with a valid cron bearer secret |

Use the route implementations and generated OpenAPI document as the source of truth for request and response schemas.
