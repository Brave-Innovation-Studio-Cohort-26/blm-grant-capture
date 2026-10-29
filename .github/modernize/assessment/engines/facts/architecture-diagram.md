# Architecture Diagram

This diagram follows a grant alert from Gmail through extraction and persistence to the dashboard. It reflects the current implementation and identifies the API as the only intended dashboard-to-data boundary.

## Application Architecture

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart TD
    subgraph Source["Grant source"]
        Gmail["Gmail grant alerts"]
    end
    subgraph Capture["Grant capture worker - Python 3.12"]
        Cron["Railway cron every 6 hours"]
        Worker["run_pipeline worker"]
        GmailClient["Gmail read-only client"]
        Ingest["Email and attachment ingestion"]
        Text["Email and PDF text extraction"]
        LLM["Structured grant extraction"]
        Validate["Pydantic and evidence validation"]
        Save["Opportunity merge and save"]
    end
    subgraph External["External services"]
        Gemini["Gemini API"]
        Bucket[("S3 compatible object storage")]
    end
    subgraph Data["Shared data layer"]
        DB[("PostgreSQL grants schema")]
    end
    subgraph Web["Dashboard connection"]
        API["FastAPI read API"]
        Browser["Static dashboard"]
    end

    Cron -->|"starts scheduled run"| Worker
    Worker -->|"fetches labelled messages"| GmailClient
    Gmail -->|"labelled alert messages"| GmailClient
    GmailClient -->|"message and attachments"| Ingest
    Ingest -->|"original email and attachments"| Bucket
    Ingest -->|"parsed message"| Text
    Text -->|"email and PDF text"| LLM
    LLM -->|"structured extraction request"| Gemini
    Gemini -->|"structured grant fields"| LLM
    LLM -->|"candidate opportunities"| Validate
    Validate -->|"validated fields and source evidence"| Save
    Save -->|"transactional upsert of grants and requirements"| DB
    Save -->|"document object keys and extracted text"| DB
    Worker -->|"writes processed marker after database commit"| Bucket
    Browser -->|"HTTPS GET with bearer token"| API
    API -->|"read opportunities, requirements, and document names"| DB
```

### Technology Stack Summary

| Layer | Technology | Version | Purpose |
| --- | --- | --- | --- |
| Grant capture worker | Python | 3.12 | Scheduled Gmail ingestion and extraction |
| Email integration | Gmail API and OAuth | Managed service | Reads labelled grant alerts |
| Extraction | Gemini API | `gemini-2.5-flash` default | Returns structured grant and requirement data |
| Validation and persistence | Pydantic, SQLAlchemy, psycopg | Requirements specify Pydantic 2.x, SQLAlchemy 2.x, psycopg 3.x | Validate extraction and write records transactionally |
| Dashboard API | FastAPI and Uvicorn | FastAPI 0.115 or later below 1.0; Uvicorn 0.30 or later below 1.0 | Authenticated read endpoints backed by PostgreSQL |
| Dashboard UI | HTML, CSS, vanilla JavaScript | Static files; no framework | Lists opportunities and fetches opportunity details |
| Database | PostgreSQL | PostgreSQL 18 in local Compose; deployed version depends on host | Stores opportunities, requirements, and document metadata |
| Source-file storage | Railway bucket or local filesystem | S3-compatible bucket in deployment | Stores original email and attachment bytes |

### Data Storage & External Services

The worker stores original `.eml` messages and attachments in an S3-compatible bucket (or local files during local runs); PostgreSQL stores opportunities, extracted requirements, and document metadata that references those files by object key. The same PostgreSQL database is read by the FastAPI service for dashboard requests. Gmail is read-only, and Gemini is used for structured extraction. The dashboard does not connect directly to Gmail, the bucket, or PostgreSQL.

### Key Architectural Decisions

- A six-hour scheduled worker captures grant alerts asynchronously; it does not call the dashboard. Failed messages are retried on a later run because the processed marker is written only after a successful database commit.
- The static dashboard connects to the separate FastAPI service over HTTPS in deployment. The API applies a bearer-token check and a specific CORS allow-list before reading PostgreSQL.
- The live dashboard integration currently covers opportunity list and detail reads only. The other dashboard metrics and application workflows remain demo data; future review or application writes should be added as authenticated API endpoints, not direct browser-to-database access.
- The eligibility-screening utility is a separate CLI; it prints results without persisting them, so it is not part of the current API or dashboard data flow.

## Component Relationships

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart LR
    subgraph cSources["Input"]
        cGmail["Gmail client"]
        cBucket[("Object storage")]
    end
    subgraph cCapture["Capture and processing"]
        cRunner["Scheduled pipeline"]
        cIngest["Message ingestion"]
        cText["Text extraction"]
        cExtract["LLM extraction"]
        cValidate["Output validation"]
        cService["Opportunity service"]
        cRepo["Opportunity repository"]
    end
    subgraph cData["Persistence"]
        cDb[("PostgreSQL")]
        cModels["Opportunity, requirement, document models"]
    end
    subgraph cDashboard["Dashboard interface"]
        cUi["Static dashboard"]
        cApi["FastAPI routes"]
        cAuth["Bearer-token dependency"]
    end

    cRunner -->|"fetches new labelled messages"| cGmail
    cRunner -->|"processes each message"| cIngest
    cGmail -->|"message contents"| cIngest
    cIngest -->|"stores originals"| cBucket
    cIngest -->|"parsed email and attachments"| cText
    cIngest -->|"passes source object keys"| cService
    cText -->|"source text"| cExtract
    cExtract -->|"structured candidates"| cValidate
    cValidate -->|"valid opportunities"| cService
    cService -->|"finds or merges records"| cRepo
    cRepo -->|"loads and saves"| cModels
    cModels -->|"SQLAlchemy mapping"| cDb
    cUi -->|"GET list and detail"| cApi
    cAuth -.->|"protects opportunity routes"| cApi
    cApi -->|"queries through shared repository"| cRepo
```

### Component Inventory

| Component | Layer | Type | Responsibility |
| --- | --- | --- | --- |
| `run_pipeline` | Capture and processing | Scheduled worker entry point | Finds labelled, unprocessed Gmail messages and retries failures on a later run |
| `gmail_client` | Input | External-service client | Reads messages through the Gmail API using read-only OAuth |
| `ingest_message` | Capture and processing | Ingestion service | Persists raw email and attachments, then parses the message |
| `storage` | Input | Storage adapter | Uses the configured S3-compatible bucket or local filesystem |
| `text_extractor` | Capture and processing | Extraction helper | Builds source text from the email and selectable PDF text |
| `llm_extractor` | Capture and processing | External-service adapter | Requests structured grant fields from Gemini or the configured local model |
| `validation` | Capture and processing | Validation layer | Checks extracted fields and verifies evidence quotes against source text |
| `opportunities.service` | Capture and processing | Business service | Inserts or merges opportunities, requirements, and document metadata |
| `opportunities.repository` | Persistence | Data access | Finds matching records and loads/saves opportunities |
| SQLAlchemy models | Persistence | ORM models | Map opportunities, requirements, and documents in the `grants` schema |
| `dashboard/demo/app.js` | Dashboard interface | Browser application | Renders live opportunity list and detail data in API mode; retains demo mode |
| `api.opportunities` | Dashboard interface | FastAPI routes | Exposes paginated/searchable opportunity list and opportunity detail reads |
| `api.auth` | Dashboard interface | Request dependency | Requires a configured bearer token for opportunity endpoints |
| `api.health` | Dashboard interface | Health route | Checks API database connectivity with `SELECT 1` |

## Alternative Deployment - Vercel and Supabase

This target removes Railway. Vercel hosts the static dashboard and FastAPI read API, while Supabase provides PostgreSQL and private object storage. Gmail ingestion still runs as a scheduled container job, such as Cloud Run Jobs triggered by Cloud Scheduler; the current batch worker is not a safe Vercel Function or Cron job without redesign.

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart TD
    subgraph altSources["Grant sources"]
        altGmail["Gmail grant alerts"]
        altGemini["Gemini extraction API"]
    end
    subgraph altScheduler["Scheduled worker host outside Vercel"]
        altCron["Cloud Scheduler"]
        altWorker["Cloud Run Jobs with capture worker"]
    end
    subgraph altVercel["Vercel"]
        altDashboard["Static grant dashboard"]
        altApi["FastAPI serverless read API"]
    end
    subgraph altSupabase["Supabase"]
        altPostgres[("PostgreSQL grants schema")]
        altStorage[("Private Supabase Storage bucket")]
    end

    altCron -->|"starts scheduled run"| altWorker
    altGmail -->|"labelled grant messages"| altWorker
    altWorker -->|"requests structured extraction"| altGemini
    altGemini -->|"returns grant fields"| altWorker
    altWorker -->|"stores raw email, attachments, and markers"| altStorage
    altWorker -->|"writes opportunities, requirements, and document keys"| altPostgres
    altDashboard -->|"HTTPS list and detail requests with bearer token"| altApi
    altApi -->|"read-only queries over pooled PostgreSQL connection"| altPostgres
```

The dashboard browser talks only to the Vercel API; database and storage credentials remain on the server side. The worker writes to Supabase using its own secrets and the `grants_app` role, while the API should use a separate read-only `grants_api` role. The API currently returns document filenames, not file downloads. Vercel Cron could replace the external scheduler only after ingestion is redesigned into short, authenticated, idempotent jobs with durable retry handling. For migration and deployment details, see the [Vercel and Supabase runbook](../../../../docs/railway-to-vercel-supabase-runbook.md).
