# Brave Like Me Grant Capture Pipeline

This repository contains a grant opportunity capture and review system built around a FastAPI backend, a lightweight browser dashboard, and a Postgres/Supabase-backed data layer. The application ingests grant-related email messages from Gmail, processes attachments, extracts structured opportunity data with an LLM, stores findings in a database, and exposes them through APIs and a dashboard UI.

## What the project does

- Monitors a Gmail label for new grant-related messages
- Downloads and stores message attachments
- Extracts text from PDFs and other documents
- Uses Claude (default), Gemini, or Ollama to normalize grant opportunity details
- Stores opportunities, application records, and ingestion runs in a relational database
- Powers a web dashboard for reviewing opportunities and pipeline activity
- Opens the Opportunities list filtered to the selected lifecycle stage when a user clicks an hourglass stage
- Supports scheduled processing through a Vercel cron job

> **Ingestion capacity:** Each `/api/cron/ingest` invocation processes a bounded batch (default: up to 5 messages, with a 240-second batch time budget). The current repository schedule is daily at 07:00 UTC, so configured capacity is at most 5 messages per day until the hosting schedule is increased. Actual schedule activation and backlog health must be verified in the hosting environment.

## Start here

New to the dashboard? Start with [First 10 minutes](docs/quick-start.md), then use the task walkthroughs:

- [Find, review, and qualify a grant](docs/workflows/review-and-qualify.md)
- [Track applications, decisions, and payments](docs/workflows/applications-and-awards.md)
- [Run and export reports](docs/workflows/reporting.md)
- [Troubleshoot common problems](docs/troubleshooting.md)
- [Grant lifecycle and terminology](docs/glossary.md)

Technical and admin references are collected in [the documentation index](docs/README.md).

## High-level architecture

The project is organized into a few main parts:

- `dashboard/app` — FastAPI application and backend logic
- `dashboard/public` — static frontend assets served by the app
- `dashboard/supabase` — SQL schema and migration files for the database
- `dashboard/app/orchestration` — message processing and scheduled pipeline workers
- `dashboard/app/ingestion` — Gmail and attachment ingestion logic
- `dashboard/app/extraction` — document parsing and LLM extraction services

## How the platform works end-to-end

The system is built as a grant intelligence pipeline that turns inbound funding messages into tracked opportunities and a reviewable grant lifecycle.

### 1) Intake and ingestion

A scheduled job or a direct cron call hits the `/api/cron/ingest` route. The cron handler calls `run_batch()`, which scans the configured Gmail label and processes up to `GMAIL_BATCH_SIZE` eligible messages, stopping between messages when `GMAIL_BATCH_TIME_BUDGET_SECONDS` is reached.

For each candidate message, the worker:

- claims the message so multiple workers do not double-process it
- fetches the raw Gmail message
- stores the original `.eml` payload in object storage
- extracts and stores each attachment
- parses the email body and headers to determine subject, sender, and structured message fields

Failed messages use exponential backoff (starting at one minute), with a maximum of five automatic attempts. After the fifth failed attempt a run moves to `dead_letter`; deferred and dead-letter messages are skipped while the worker scans for another eligible message. An administrator can retry a failed or dead-letter run with `POST /api/ingestion-runs/{message_id}/retry`, which resets its attempt counter.

This logic lives in the orchestration and ingestion layers under `dashboard/app/orchestration/` and `dashboard/app/ingestion/`.

### 2) Document extraction and AI normalization

Once the email and attachments are stored, the system builds a merged source context from:

- the original email text
- extracted attachment text
- PDF and document content extracted with PyMuPDF/text extraction utilities

The extraction layer then sends that combined source text to the configured AI provider (Claude by default; Gemini or Ollama as alternatives). The LLM extracts fields such as:

- title and funder
- deadline and funding amount
- funding program or cycle
- eligibility details and requirements
- application notes and supporting evidence

The extracted result is validated through schema and business checks before it is persisted. This prevents malformed or unrealistic grant entries from entering the database.

### 3) Opportunity persistence and merging

The application turns the validated LLM output into `Opportunity`, `Document`, and `Requirement` records. If a grant appears again later with the same or compatible title/funder, it is merged with the existing record instead of duplicated.

This keeps the system from overcounting recurring notices while still preserving new requirements and attachments discovered across multiple messages.

### 4) Pipeline and review workflow

Once a grant opportunity exists, the platform moves it through a managed lifecycle using the rules in `dashboard/app/pipeline/rules.py`. The core stages are:

1. New Suspects
2. Prospects
3. Qualified
4. LOI and/or Application
5. Final Presentation
6. Award Notification — Close Win/Loss
7. Grant Setup
8. Grant Activation
9. Stewardship & Reporting

The system enforces rules such as:

- grants move forward one stage at a time
- award decisions are only recorded at the award-notification stage
- missing required fields prevent advancing the grant
- role-based permissions restrict who can move grants forward or record decisions

This makes the workflow operational rather than just a static list: funders, teams, and grant states are governed by business logic.

### 5) API and dashboard experience

The backend exposes these operational functions over FastAPI:

- health checks and database connectivity checks
- list/read APIs for opportunities and ingestion history
- cron access for automated scheduled ingestion
- grant lifecycle management logic and reporting endpoints

The frontend in `dashboard/public` renders the dashboard as a static interface that reads the API and helps users track pipeline progress, opportunities, and grants in flight.

### 6) Full operational loop

The complete workflow looks like this:

1. Email arrives in Gmail and is labeled for processing
2. The configured Vercel Cron schedule requests a bounded batch (default up to 5 eligible messages per invocation; current repository schedule: 07:00 UTC daily; hosted schedule activation is deployment-dependent)
3. Message is claimed and stored
4. Attachments are saved and parsed
5. Source text is enriched and sent to the LLM
6. Extracted opportunity is validated and persisted
7. Records are merged with existing opportunities when appropriate
8. Staff review the grant in the dashboard and advance it through pipeline stages
9. Awards, activations, and stewardship work are tracked over time

### 7) Data model and storage

The platform uses a relational database (Supabase/PostgreSQL) to keep the operational state. Key concerns include:

- ingestion runs and processing failures
- opportunity records
- grant requirements and supporting documents
- pipeline stage and outcome state
- user role and access logic for workflow actions

The schema lives under `dashboard/supabase` and the ORM models live under `dashboard/app/db/models`.

## Tech stack

- Python 3.12 (default development version); CI targets 3.12–3.14, with 3.13 and 3.14 compatibility provisional until their matrix jobs pass
- FastAPI
- SQLAlchemy + PostgreSQL / Supabase
- Google APIs for Gmail integration
- Claude (Anthropic API) for extraction, with Gemini or Ollama as alternatives
- PyMuPDF and document parsing utilities
- Static HTML/JavaScript frontend

## Repository layout

```text
.
├── README.md
├── dashboard/
│   ├── requirements.txt
│   ├── vercel.json
│   ├── .env.example (if present in your local setup)
│   ├── app/
│   │   ├── main.py
│   │   ├── run_worker.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── extraction/
│   │   ├── ingestion/
│   │   ├── opportunities/
│   │   ├── orchestration/
│   │   ├── pipeline/
│   │   └── screening/
│   ├── public/
│   └── supabase/
│       ├── schema.sql
│       └── migrations/
└── .gitignore
```

## Documentation

- [Documentation index](docs/README.md)
- [Foundation demo walkthrough](docs/foundation-demo-guide.md)
- [Demo acceptance and recovery checklist](docs/demo-acceptance.md)
- [First 10 minutes](docs/quick-start.md)
- [User guide](docs/user-guide.md)
- [Workflows](docs/workflows/review-and-qualify.md)
- [Glossary](docs/glossary.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Architecture](docs/architecture.md)
- [Local development](docs/local-development.md)
- [API guide](docs/api.md)
- [Deployment runbook](docs/deployment.md)
- [Operations runbook](docs/operations.md)
- [Security and privacy](docs/security-and-privacy.md)
- [Testing guide](docs/testing.md)
- [Contributor guide](docs/contributing.md)
- [Changelog](CHANGELOG.md)

## Local setup

1. Open a terminal in the project root.
2. Create and activate a virtual environment:

```bash
cd dashboard
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Create a local `.env` file in `dashboard/` with the variables required by the app. At minimum, the application expects configuration such as:

```env
API_DATABASE_URL=your_supabase_transaction_pooler_url
WORKER_DATABASE_URL=your_supabase_transaction_pooler_url
SUPABASE_URL=your_supabase_url
SUPABASE_ANON_KEY=your_supabase_anon_key
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
GMAIL_CLIENT_ID=your_gmail_client_id
GMAIL_CLIENT_SECRET=your_gmail_client_secret
GMAIL_REFRESH_TOKEN=your_gmail_refresh_token
ANTHROPIC_API_KEY=your_anthropic_api_key
```

The settings framework also supports optional values for the selected LLM provider, Supabase storage, and other operational configuration.

## Running the API

From the `dashboard` directory:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The app exposes the API on `http://localhost:8000` and includes routes such as health checks, opportunities, ingestion reporting, and cron endpoints.

## Running regression tests

From the `dashboard` directory, run the backend unit tests and the frontend pipeline view test:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
node tests/pipeline_view_test.js
```

The PostgreSQL retry/concurrency tests run when `TEST_DATABASE_URL` points to a disposable database initialized by `python tests/validate_postgres_migrations.py`. The GitHub Actions workflow starts PostgreSQL, validates the schema/migrations and role grants, then runs the full suite.

## Running the worker

The project includes a scheduled ingestion worker that claims messages individually and processes a bounded batch per invocation.

```bash
cd dashboard
python app/run_worker.py
```

This is designed to support a cron or periodic scheduler for routine ingestion.

## Current deployment configuration

The repository currently includes `dashboard/vercel.json` for Vercel serverless deployment and a daily ingestion schedule. This describes the checked-in configuration only; it does not establish that a Vercel deployment is active or that Vercel is the team's selected long-term host. The team has discussed evaluating alternatives, including Coolify, but the hosting decision remains open. Keep Supabase Cloud as the managed database/auth/storage service unless the project owner approves a change.

Before using any host, follow [the deployment runbook](docs/deployment.md), verify its runtime and scheduler limits, configure environment secrets, and complete the staging acceptance checks. Do not treat a repository config file as proof of a deployed or functioning service.

## Database and pipeline notes

- The schema definitions live under `dashboard/supabase/`
- Apply `schema.sql` first, then the numbered SQL migrations in order. The numbered migrations add lifecycle/reporting, ingestion retry, audit-history, and application/receipt integrity controls. Apply every migration in filename order and verify against the migration runbook before using a database.
- Application models and ORM configuration are located under `dashboard/app/db/`
- The orchestration layer handles message ingestion from Gmail and pipeline processing of extracted grants

## Primary API areas

- `GET /api/health` — application and database health check
- `GET /api/opportunities` — list discovered grant opportunities
- `GET /api/opportunities/{id}` — read an opportunity by id
- `GET /api/ingestion-runs` — review batching and ingestion execution history
- `POST /api/ingestion-runs/{message_id}/retry` — reset a failed/dead-letter ingestion run (admin only)
- `GET /api/cron/ingest` — scheduled ingestion route used by cron automation

## Notes

This repository contains an operational grant pipeline with real Gmail ingestion, LLM extraction, Supabase-backed persistence, and role-aware dashboard workflows. Hosted staging and end-to-end acceptance with real credentials have not been established solely from the repository or automated unit tests.

Before running it in a real environment, ensure the following are correctly configured:

- database pooler URLs and SSL settings
- Gmail OAuth credentials and label configuration
- LLM provider API key
- CORS origins for your deployment
- Supabase storage or bucket settings if document storage is enabled

## License

This project does not currently include a repository license file. If you plan to share or distribute the code, confirm the appropriate legal and organizational licensing requirements before doing so.
