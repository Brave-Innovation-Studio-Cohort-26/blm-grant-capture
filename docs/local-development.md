# Local development and developer onboarding

> **Document control** — Last verified: 2026-12-09 | Applicable source revision: `a77259b` (`ez-v2-review`) | Audience: developers and QA contributors | Owner: developer experience owner (role owner/contact still needs project-owner assignment).

This guide separates three different activities so a new contributor does not accidentally connect a local process to production data:

1. Install dependencies and run automated tests without live service credentials.
2. Run the interactive dashboard against a **dedicated non-production Supabase project**.
3. Run Gmail ingestion only when the required OAuth, LLM, and private-storage integrations are deliberately configured.

The repository does not currently include a supported demo-data seed script or a one-command local database bootstrap. Do not invent a seed command, insert sample data into a shared environment, or use production credentials for local development.

## Prerequisites

| Tool | Required for | Version / note |
| --- | --- | --- |
| Python | API, worker, backend tests | Python 3.12 is the established baseline |
| Node.js and npm | Browser/UI tests | Node.js 20; use the lockfile with `npm ci` |
| PostgreSQL 16 | Disposable migration/integration tests | Docker is one convenient option |
| Supabase project | Interactive API/dashboard | Use a dedicated non-production project and its transaction pooler |
| Gmail OAuth credentials | Live ingestion only | Not needed for unit tests or ordinary UI development |
| LLM provider credentials | Live extraction only | Anthropic, Gemini, or a configured local Ollama service |
| Supabase Storage S3 credentials | Attachment persistence | Needed only for worker/ingestion flows |

## 1. Clone and install

From the repository root:

```bash
git clone https://github.com/Brave-Innovation-Studio-Cohort-26/blm-grant-capture.git
cd blm-grant-capture
git switch ez-v2-review
```

Create a Python virtual environment from the `dashboard` directory.

**Windows PowerShell**

```powershell
cd dashboard
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again. This changes policy only for the current PowerShell process.

**macOS / Linux**

```bash
cd dashboard
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

The checked-in template is `dashboard/.env.example`; the local file must be `dashboard/.env`. Do not put credentials in the repository-root `.env`, commit either file with secrets, or paste real credentials into an issue or pull request. `dashboard/.gitignore` excludes the local `.env`.

## 2. Choose the local development mode

### Mode A — Install and run tests (no Supabase/Gmail credentials)

You can install Python dependencies and run the unit/frontend checks without connecting the application to a live Gmail mailbox or production database.

From the repository root, with the Python environment activated:

```bash
python -m unittest discover -s dashboard/tests -p "test_*.py" -v
python -m compileall -q dashboard/app dashboard/tests
```

The PostgreSQL-backed tests are skipped unless `TEST_DATABASE_URL` is set. The UI test dependencies are installed separately:

```bash
cd dashboard
npm ci
node tests/pipeline_view_test.js
npx playwright install chromium
npm run test:ui
```

The Playwright command runs the responsive/accessibility browser checks. It requires a browser installation; on Linux CI, use `npx playwright install --with-deps chromium`.

### Mode B — Run the interactive dashboard locally

The API's database connection helper currently accepts either SQLite URLs or an SSL-enabled Supabase transaction-pooler URL, but the application models use the PostgreSQL `grants` schema. A generic local SQLite file is therefore **not a supported full application database setup**. For an interactive dashboard with database-backed screens, use a dedicated non-production Supabase project.

1. Create or obtain a dedicated development Supabase project. Do not reuse production.
2. Apply the schema and migrations only if this is a new, empty project that has been approved for initialization. See [Database initialization](#database-initialization).
3. In Supabase, create/confirm the restricted `grants_api` and `grants_app` database roles as defined by the schema and migrations, and set their passwords through the approved secret-management process.
4. Copy the **transaction pooler** connection strings (port `6543`, `sslmode=require`) for the API and worker roles. The API uses `grants_api`; the worker uses `grants_app`.
5. Edit `dashboard/.env` and set at least:

```dotenv
API_DATABASE_URL=postgresql://grants_api.YOUR_PROJECT_REF:YOUR_PASSWORD@YOUR_POOLER_HOST:6543/postgres?sslmode=require
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_ANON_KEY=YOUR_PUBLIC_ANON_KEY
AUTH_COOKIE_SECURE=false
```

Use the actual project reference, pooler host, username, and password supplied by Supabase. Do not use a service-role key in the browser or in `SUPABASE_ANON_KEY`. `AUTH_COOKIE_SECURE=false` is only for localhost HTTP; never carry it into staging or production.

6. From the `dashboard` directory, start the API:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

On Windows, `py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload` is equivalent.

7. Verify the local service:

- `http://127.0.0.1:8000/` — static dashboard
- `http://127.0.0.1:8000/docs` — FastAPI interactive API reference
- `http://127.0.0.1:8000/api/health` — database-backed health check; it should return `{"status":"ok"}` only when the API database connection works.
- Sign in with an organization test account provisioned in the development Supabase Auth project. The app does not provide a local fake-login mode.

If the dashboard loads but the health endpoint fails, check `API_DATABASE_URL`, pooler host/port, SSL mode, database-role password, schema/migration state, and Supabase network restrictions. If login fails, check `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and that the test user exists in the development Auth project.

### Mode C — Run the Gmail ingestion worker (optional)

Do not run the worker as part of ordinary dashboard development. It can read real mailbox content and write source emails, attachments, and extracted records to the configured database/storage.

Only enable it after a project owner has approved a dedicated test mailbox and non-production destination. Configure these in `dashboard/.env`:

- `WORKER_DATABASE_URL` — the non-production `grants_app` transaction-pooler URL.
- `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, and optionally `GMAIL_LABEL`.
- One extraction provider: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or a running local Ollama service with `LLM_PROVIDER=ollama`.
- Private Supabase Storage settings: `SUPABASE_STORAGE_BUCKET`, `SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_ACCESS_KEY`, and `SUPABASE_S3_SECRET_KEY`.

Then, from `dashboard`:

```bash
python app/run_worker.py
```

The worker processes a bounded batch and persists data. Do not point it at a personal or production Gmail account, shared production database, or production storage bucket during development.

## Database initialization

The database bootstrap is **not** a routine reset command.

- `dashboard/supabase/schema.sql` describes a safe, repeatable bootstrap for a **new Supabase project**. It creates the `grants` schema, tables, restricted roles, grants, and row-level security policies. It does not seed demo opportunities.
- Apply the numbered SQL files in `dashboard/supabase/migrations/` in filename order after the base schema. Review the SQL and confirm the target project before applying.
- Do not run the bootstrap/migrations against production or a populated project as a shortcut. For an existing environment, follow the project migration/release procedure and take the required backup first.
- The API and worker expect the separate `grants_api` and `grants_app` roles. Do not connect the application using the Supabase owner or service-role credentials.

### Disposable PostgreSQL migration test

The migration validator applies the schema and migrations, inserts synthetic records, exercises integrity rules, and removes test records. Run it **only against a newly created disposable PostgreSQL database**. Never use a shared Supabase project or production URL for `TEST_DATABASE_URL`.

Example using Docker:

```bash
docker run --name blm-grants-test-db \
  -e POSTGRES_DB=grants_test \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -p 5432:5432 -d postgres:16
```

From the `dashboard` directory:

**Windows PowerShell**

```powershell
$env:TEST_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/grants_test"
py tests/validate_postgres_migrations.py
py -m unittest discover -s tests -p "test_*.py" -v
```

**macOS / Linux**

```bash
export TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/grants_test"
python tests/validate_postgres_migrations.py
python -m unittest discover -s tests -p "test_*.py" -v
```

When finished, remove the disposable container:

```bash
docker rm -f blm-grants-test-db
```

The test validator uses a direct PostgreSQL connection; this does not mean the running application accepts an arbitrary local PostgreSQL URL. The application's runtime connection helper currently enforces the Supabase transaction-pooler format for PostgreSQL.

## Demo data and safe demonstrations

There is currently no repository-supported demo seed script or fixture loader for populating a fresh dashboard with realistic opportunity records. The schema bootstrap intentionally creates tables and policies, not sample grant records.

Until a reviewed seed/fixture workflow is added:

- Use only an approved non-production environment and approved synthetic or sanitized records.
- Do not copy Foundation, applicant, donor, or mailbox data into a developer laptop or public test environment without authorization.
- Do not create sample rows manually in a shared or production database.
- If a demo needs populated records, request an approved seed dataset and document its provenance, reset procedure, and cleanup owner before loading it.

## Environment variable reference

The complete starter template and inline comments are in [`dashboard/.env.example`](../dashboard/.env.example). The main groups are:

| Variable group | Used by | Required when |
| --- | --- | --- |
| `API_DATABASE_URL` | Dashboard/API | Calling database-backed API routes |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Authentication | Signing in or validating sessions |
| `AUTH_COOKIE_SECURE` | Authentication cookies | Set `false` only for local HTTP |
| `WORKER_DATABASE_URL` | Worker | Running ingestion |
| `GMAIL_*` | Gmail client | Reading the approved test mailbox |
| `ANTHROPIC_*`, `GEMINI_*`, `OLLAMA_*` | Extraction | Running LLM extraction |
| `SUPABASE_STORAGE_*` | Attachment storage | Persisting raw messages and attachments |
| `CRON_SECRET` | Scheduled route | Calling the protected cron endpoint |
| `CORS_ORIGINS` | CORS middleware | Only when the dashboard/API are served from separate origins |

Keep local, staging, and production credentials separate. Rotate any credential accidentally committed or shared.

## Pull request workflow

- Use `ez-v2-review` as the implementation/source-of-truth branch.
- Use `dev-review` as the staging branch.
- Create a focused feature branch from the current source-of-truth commit and open a PR targeting `ez-v2-review`.
- Do not push feature work directly to either shared branch.
- Run the relevant backend, migration, frontend, responsive, and accessibility checks; merge only after required CI and review pass.
- Update this guide when commands, dependencies, environment variables, schema, auth, or local workflows change.
