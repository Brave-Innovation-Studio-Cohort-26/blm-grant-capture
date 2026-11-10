# Brave Like Me Grant Capture

The active application lives in [`dashboard_2`](./dashboard_2/). It is
deployed as one Vercel project backed by Supabase for PostgreSQL, Auth, and
private object storage. Vercel Cron runs bounded, one-message ingestion jobs.

Start with the [Dashboard 2 README](./dashboard_2/README.md) for Supabase
setup, environment variables, local development, tests, and deployment.

## Local development

From PowerShell:

```powershell
Set-Location .\dashboard_2
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Configure `.env` with staging credentials, then follow the README to run the
API, dashboard, or bounded worker. Run tests with `python -m pytest`.

## Repository layout

- `dashboard_2/` — active Vercel application, API, worker, tests, and Supabase
  schema.
- `docs/` — project and deployment documentation.
- `grant-pipeline/` — retained legacy implementation for reference only; it is
  not the active application and its old deployment instructions do not apply.
