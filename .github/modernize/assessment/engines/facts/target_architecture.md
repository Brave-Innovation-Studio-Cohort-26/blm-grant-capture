# Grant Capture System — Target Architecture

## 1. Overview

The Grant Capture System turns grant-opportunity emails and their attachments into validated, structured records that people can review and use. It ingests source messages, extracts grant information, persists canonical records in PostgreSQL, and exposes completed opportunities through a dashboard.

The repository contains two complementary architectural directions:

- **`grant-pipeline`** provides the backend processing engine for ingestion, extraction, validation, and persistence.
- **`ez-dev-ui`** emphasizes a dashboard-oriented deployment with Vercel, Supabase, read-only API access, and bounded worker execution.

The target architecture combines the processing capabilities of `grant-pipeline` with the operational controls and security boundaries of `ez-dev-ui`. The worker and dashboard are separate application layers over a shared PostgreSQL data store.

## 2. Goals

The system should:

- Monitor a mailbox or labeled inbound source for grant opportunities.
- Ingest raw email and attached documents while retaining source evidence.
- Extract structured opportunity information from noisy messages and documents.
- Validate and score extracted content before it is available for review.
- Store canonical opportunities, requirements, documents, and ingestion-run state.
- Provide a user-facing dashboard for review and operational monitoring.
- Support bounded execution, retries, idempotent processing, and traceability.

## 3. Business Problem

Grant opportunities arrive through email notifications from services such as GrantStation. Messages are inconsistent and may contain relevant information in the email body, PDFs, or supplemental attachments. The system must transform this unstructured content into consistent grant records without treating AI-generated extraction as authoritative truth.

## 4. System Context

The system connects:

- An external mailbox or Gmail label containing grant emails.
- Source documents, including PDF attachments.
- An AI extraction provider, such as Gemini.
- PostgreSQL for canonical grant data and operational state.
- A dashboard/API for user review and monitoring.

The external boundary is intentionally narrow: source email and attachments enter the system; extracted metadata and persisted opportunities are presented for review through the dashboard.

## Branch-by-branch comparison

### Database

- **`grant-pipeline`:** Uses PostgreSQL migrations and the canonical `grants.opportunities`, `grants.requirements`, and `grants.documents` tables. Its persistence focus is extracted grant data, processing artifacts, and transactional integrity.
- **`ez-dev-ui`:** Retains the same grant-domain model and adds `grants.ingestion_runs` for job state, retries, and stale-run recovery. It also separates dashboard read access from worker write access.
- **Target:** Keep the grant-pipeline domain schema, add explicit ingestion-run tracking and retry/idempotency state, and enforce distinct read-only dashboard and write-capable worker roles.

### API and access boundaries

- **`grant-pipeline`:** Provides processing-oriented ingestion, opportunity, and health APIs, with less emphasis on dashboard authentication.
- **`ez-dev-ui` starting point:** Provides a protected, read-only FastAPI boundary for dashboard queries using a shared `API_ACCESS_TOKEN`; its Vercel cron worker is separately protected by `CRON_SECRET`.
- **Target:** Replace the shared preview token with individual Supabase Auth accounts. Store access and refresh tokens in `HttpOnly`, `SameSite=Strict` cookies, use `Secure` cookies in production, and do not expose a public worker route from the dashboard API. Browser clients must not connect directly to privileged database or storage layers.

### Ingestion and processing

- **`grant-pipeline`:** Gmail ingestion fetches labeled messages, stores raw email and attachments, and passes messages to the processing orchestration. Its model is suited to backend processing and does not inherently impose a single-message execution cap.
- **`ez-dev-ui` starting point:** Adds scheduled, bounded processing, including a one-message cap for Vercel/Hobby execution, together with run-state tracking, retries, and stale-run recovery.
- **Target:** Retain the pipeline orchestration and extraction engine, while adding idempotency, observable run state, retry-safe processing, and environment-appropriate work limits. Run the bounded job in a separate Railway cron worker; retain the one-message-per-invocation cap and tune the schedule for its runtime and provider limits.

### Extraction stack

- **`grant-pipeline`:** Provides the processing stack in `app/extraction` (PDF and text extraction, LLM prompts, and validation), `app/evaluation` (scoring and metrics), `app/screening` (profiles and gates), and `app/opportunities` (service and repository abstractions).
- **`ez-dev-ui`:** Reuses the same extraction flow but emphasizes controlled invocation behind a bounded worker. The target implementation preserves both Gemini production extraction and the local Ollama option for development/testing.
- **Target:** Keep the extraction, evaluation, screening, and opportunity-domain components as the processing core; add execution controls and observability around them rather than duplicating their logic.

### Deployment and storage

- **`grant-pipeline`:** Uses a Dockerized Python service on Railway, cron-like scheduling, PostgreSQL, and object storage for raw email and documents.
- **`ez-dev-ui`:** Uses Vercel for the dashboard/API and bounded cron execution, with Supabase PostgreSQL and private Supabase Storage.
- **Target:** Run the pipeline in a backend worker service and deploy the dashboard separately. They may use Railway and Vercel/Supabase respectively, but must share a consistent PostgreSQL and storage design. Keep original `.eml` files and attachments private; expose only metadata or filenames to the dashboard unless document access is explicitly required.

## 5. Target Architecture

```mermaid
flowchart TD
    Gmail["Gmail / grant mailbox"]
    Worker["Separate Railway cron worker<br/>one message per run"]
    Ingestion["Email fetcher / ingestion<br/>List labeled messages<br/>Download raw email and attachments"]
    Processing["Extraction pipeline<br/>Parse email, text, and PDFs<br/>Run LLM extraction and validation<br/>Normalize grant data"]
    DB[("PostgreSQL · canonical grants schema<br/>grants.opportunities<br/>grants.requirements · grants.documents<br/>grants.ingestion_runs")]
    API["Dashboard API<br/>Authenticated, read-only access"]
    Auth["Supabase Auth<br/>Individual user sessions"]
    UI["Browser dashboard<br/>Review and monitoring"]
    LLM["AI extraction provider"]
    Storage[("Private object storage<br/>Raw .eml files and attachments")]

    Gmail --> Worker
    Worker --> Ingestion
    Ingestion --> Storage
    Ingestion --> Processing
    Processing <--> LLM
    Processing --> DB
    DB --> API
    Auth --> API
    API --> UI
```

The worker owns mailbox access, ingestion, processing, and database writes. It runs as a separate Railway cron service, not as a public API route, and processes one message per invocation. The Vercel dashboard/API exposes only authenticated read operations for opportunity review and operational visibility. Individual Supabase Auth sessions are stored in `HttpOnly`, `SameSite=Strict` cookies (`Secure` in production). Browser clients never receive database credentials, Auth tokens, or direct access to private source artifacts.

## 6. Components and Responsibilities

### 6.1 Ingestion

#### Responsibilities

- Connect to Gmail or the configured mailbox source.
- Find relevant labeled messages and skip messages already processed.
- Preserve raw email, attachments, and normalized message metadata.
- Associate stored artifacts with the source message and ingestion run.
- Enforce an explicit per-invocation processing cap; the Railway worker processes one message per invocation.

#### Design intent

Treat the original email and attachments as source-of-truth evidence so processing can be audited and replayed.

### 6.2 Extraction and validation

#### Responsibilities

- Parse email text and extract text from supported documents, including PDFs.
- Use an LLM to produce structured grant data.
- Validate the extracted output against schemas and business rules.
- Retain links between extracted claims and their originating message or documents.

Fields of interest include opportunity title, organization, funding amount, deadline, eligibility criteria, application requirements, and supporting document names.

#### Design intent

AI produces draft intelligence for review, not final business decisions.

### 6.3 Canonical data model

The domain is centered on:

- **Opportunity:** Core grant record, summary, funding information, and deadlines.
- **Requirement:** Eligibility, document, and application requirements associated with an opportunity.
- **Document:** Source attachment or evidence reference.
- **Ingestion run:** Processing state, outcomes, retry information, and operational history.

Keep grant records and requirements normalized, and retain original documents separately to preserve evidentiary context.

### 6.4 Persistence and operational state

PostgreSQL stores canonical records in `grants.opportunities`, `grants.requirements`, and `grants.documents`, with `grants.ingestion_runs` tracking processing state. Writes should be transactionally consistent and safe to retry. Run tracking should make it possible to identify failed, stale, or retried work and to avoid creating duplicate records when a message is replayed. Use a read-only database role for dashboard queries and a separate write role for the worker.

Private object storage holds raw `.eml` files and attachments. Stored records should retain references to their source artifacts without making those artifacts publicly accessible; the dashboard should expose only filenames or metadata unless access to a source document is explicitly needed.

### 6.5 Dashboard API and UI

The API provides authenticated, read-only access for:

- Opportunity list and detail views.
- Filtering and search, including award-related filters where supported.
- Operational health and completed-run visibility.

The browser dashboard calls the API rather than querying PostgreSQL directly. Individual users authenticate through Supabase Auth. The API validates their session and stores access and refresh tokens in `HttpOnly` cookies; refresh is handled server-side. The API process uses only the read-only database role. Worker credentials and write access remain exclusive to the separate Railway worker.

## 7. Runtime Flows

### 7.1 Ingestion and processing

1. The separate Railway cron worker scans the mailbox or configured Gmail label.
2. It identifies eligible messages, checks idempotency state, and applies the configured per-run processing cap.
3. It records an ingestion run and stores the raw message and attachments privately.
4. It parses email content and supported documents.
5. The extraction layer produces structured candidate data.
6. Validation checks the candidate output before persistence.
7. The worker writes opportunities, requirements, document references, and run results to PostgreSQL.
8. It records the message’s processing outcome so retries do not create duplicates.

### 7.2 Dashboard review

1. A user opens the dashboard.
2. The dashboard requests data from the protected API.
3. The API performs read-only queries against PostgreSQL.
4. The UI renders opportunity lists, filters, detail views, and operational status.
5. The user reviews extracted opportunity details and supporting information.

## 8. Deployment Views

### 8.1 `grant-pipeline` direction

- Railway-hosted Python cron service, separate from the dashboard API.
- Docker-based runtime with scheduled or cron-style execution.
- Object storage for raw `.eml` and attachment retention.
- PostgreSQL for structured persistence.

**Strengths:** A straightforward operational model with direct control of the backend processing pipeline.

**Trade-offs:** The backend service alone is not a complete product-oriented dashboard. It is less focused on user-facing authentication and dashboard access.

### 8.2 `ez-dev-ui` direction

- Vercel-hosted static dashboard and read-only API.
- Supabase for PostgreSQL and private storage.
- Individual user authentication through Supabase Auth.
- Vercel Cron invokes an authenticated API handler for bounded one-message runs.
- Separate read-only API and write-capable ingestion database credentials are
  configured as server-side Vercel environment variables.
- This is the self-contained `dashboard_2` fallback deployment; it requires no
  Railway service.

**Strengths:** Product-oriented dashboard deployment, clearer access boundaries, and controlled worker behavior.

**Trade-offs:** Bounded Vercel execution and schedule limits may constrain
throughput; the fallback runs ingestion in the same hosting platform as the
dashboard rather than in a separate backend service.

### 8.3 Recommended deployment

The recommended primary deployment keeps the pipeline in a separate Railway
backend worker with explicit run state, idempotency, and bounded one-message
invocations. The `dashboard_2` fallback instead runs the bounded worker through
the authenticated Vercel Cron route, so the dashboard and ingestion require no
Railway deployment. Both deployment choices use one canonical grants schema in
Supabase PostgreSQL and private Supabase Storage for raw artifacts. Provision
dashboard users individually through Supabase Auth; use `HttpOnly`,
`SameSite=Strict`, `Secure` production cookies. Keep `grants_api` read
credentials separate from `grants_app` write credentials and expose neither to
the browser.

## 9. Security and Operational Requirements

- Keep raw mail and attachments in private storage.
- Never expose database credentials to browser code.
- Use separate database roles for worker writes and dashboard reads.
- Authenticate dashboard users individually with Supabase Auth; do not use a shared preview token as user identity.
- Keep access and refresh tokens in `HttpOnly`, `SameSite=Strict` cookies; require `Secure` cookies in production.
- Protect the Vercel Cron route with a randomly generated `CRON_SECRET`; never
  allow unauthenticated ingestion requests.
- Keep API and worker credentials separate, even when both are stored in the
  same Vercel project environment for the standalone fallback.
- Enforce read-only behavior at the dashboard API and database-role boundaries.
- Make retries and reprocessing idempotent.
- Track run status, failures, and retries; do not silently mark failed processing as successful.
- Preserve source-message and attachment references for auditability.
- Treat extracted AI output as a candidate record subject to validation and human review.
- Bound worker execution to one message per run and account for mailbox, AI-provider, storage, and hosting rate limits.

## 10. Risks and Constraints

- Email content may be inconsistent, incomplete, or formatted unexpectedly.
- PDF text extraction may fail or produce incomplete content.
- LLM output may hallucinate, omit, or misclassify fields.
- Provider rate limits and bounded hosting runtimes may constrain processing throughput.
- Public dashboard surfaces must not expose credentials, private documents, or raw source messages.
- Retries must account for partial failures across artifact storage and database writes.

## 11. Architectural Summary

The Grant Capture System is a grant-intelligence pipeline with a separate review surface:

1. Ingest source messages and preserve their evidence.
2. Parse and extract relevant claims from email and attachments.
3. Validate the candidate data.
4. Persist normalized grant records and ingestion history.
5. Expose completed records through a protected, read-only dashboard API.

The target combines the `grant-pipeline` processing core with the `ez-dev-ui` operational controls: private storage, run tracking, idempotency, explicit credential boundaries, individual user authentication, a separate bounded Railway worker, and an authenticated read-only dashboard layer.
