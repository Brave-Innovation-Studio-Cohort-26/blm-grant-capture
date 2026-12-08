# Security and privacy

> **Document control** — Last verified: 2026-11-30 | Applicable revision: current source (no live deployment verification) | Audience: Foundation users, administrators, and technical owners | Owner: security owner (individual/contact to be designated).

This guide summarizes controls visible in the repository. It is not a security certification or confirmation of a hosted deployment's configuration.

## Trust boundaries and credentials

- The browser calls the FastAPI application and does not connect directly to PostgreSQL.
- Supabase Auth credentials establish an HTTP-only session. Production cookies must use HTTPS and `AUTH_COOKIE_SECURE=true`.
- Database URLs, Gmail OAuth refresh credentials, LLM API keys, cron secret, and storage S3 credentials are server-side secrets. Never put them in browser code or commit them.
- `SUPABASE_ANON_KEY` is a public/anon key used for Supabase Auth; it is not a substitute for database or service-role credentials.
- Opportunity content and extracted document text are processed by the configured LLM provider (Claude via the Anthropic API by default, or Gemini/Ollama). Do not put sensitive data into a provider workflow unless approved by the organization.
- Treat grant notices, email content, requirements, and application details as organizational data. Share only through approved channels.

## Database access roles

The schema configures separate PostgreSQL logins:

- `grants_api` is used for web read paths and has read-only access to application data.
- `grants_app` is used for worker and write operations, including authenticated API mutations and scheduled ingestion.

The API separately checks each signed-in user's application role (`viewer`, `contributor`, `grant_writer`, or `admin`). Database credentials and user roles are different controls: never grant a staff member a database login to solve a UI permission issue.

## Application-role matrix

| Role | Current API permissions |
| --- | --- |
| Viewer | Read and export; no pipeline/application mutation |
| Contributor | Add/edit opportunities, manage tasks, create/update applications, and move grants through ordinary later stages |
| Grant writer | Contributor actions plus confirm fit, qualify, record grant outcomes/application decisions, and record receipts |
| Admin | Grant-writer actions plus role assignment, legacy import, and ingestion retry |

This describes implementation, not policy approval. The role rules must be confirmed by the Foundation decision owner. Role and retry endpoints are admin-only and are not represented as a staff-facing dashboard screen.

## Authentication hardening and verification limits

The application delegates password verification, token validation, refresh-token rotation, and TOTP factor verification to Supabase Auth. The dashboard implements authenticator enrollment and challenge/verification; role listing and role changes require an Admin session at assurance level `aal2`. The app does not implement its own login rate limiter, password policy, or breached-password checks. These must be configured and verified in the managed Supabase Auth project; do not assume they are enabled from the presence of the login endpoint.

Before demo sign-off, the Supabase project owner should provide sanitized evidence of:
- MFA policy and which staff accounts are enrolled or required to enroll.
- Password policy and breached-password protection settings, where supported.
- Auth rate limits and abuse controls for password login and token refresh.
- Redirect URL allow-list and email-confirmation policy appropriate to the organization.

The repository has automated unit coverage for cookie flags, token refresh behavior, missing/expired sessions, and application/pipeline role helpers. The new role-matrix test covers Viewer, Contributor, Grant Writer, Admin, missing role, and unknown role for application writes and pipeline operations. It does not replace live tests with real Supabase users.

## Content Security Policy

`dashboard/vercel.json` declares a Content-Security-Policy. The FastAPI `SecurityHeadersMiddleware` does not set CSP. Vercel's current configured directives are:

```text
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;
font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self';
frame-ancestors 'none'; base-uri 'self'; form-action 'self'
```

The policy permits inline styles and Google Fonts stylesheets but limits scripts to same-origin. A configured header is not evidence that the hosted deployment emits it or that all routes/assets work under it. Verify the deployed response and browser console after frontend or hosting changes.

## Response-header sources

| Header | FastAPI middleware | Vercel config |
| --- | --- | --- |
| Content-Security-Policy | Not set | Configured as above |
| Referrer-Policy | `no-referrer` | `no-referrer` |
| X-Content-Type-Options | `nosniff` | `nosniff` |
| X-Frame-Options | `DENY` | `DENY` |
| Permissions-Policy | `camera=(), microphone=(), geolocation=()` | Same value |
| Cross-Origin-Opener-Policy | `same-origin` | Not configured |
| Cache-Control / Pragma | API responses: `no-store` / `no-cache` | Not configured |

The FastAPI middleware and Vercel configuration now both declare `no-referrer`. Check the deployed response for the effective header and any duplicate values. The automated header tests cover FastAPI middleware, not Vercel's final response. See the [security and access-control review](security-access-control-review.md) for the verification limitation.

Example header checks:

```powershell
curl.exe -sS -D - -o NUL https://your-deployed-host/
curl.exe -sS -D - -o NUL https://your-deployed-host/api/health
```

Check the browser Network panel for the actual document response and the Console for CSP violations. If a warning appears, capture the exact directive and asset URL; do not broaden sources or add `unsafe-eval` without security review.

## Access and incident reporting

Request role changes from a workspace administrator. Do not share passwords, session cookies, API keys, or credentials in screenshots or support requests. Report suspected exposure promptly through the organization's approved security contact.


## LLM extraction provenance and source retention

Each extraction attempt records a UUID, Gmail message ID, outcome, provider/model, versioned prompt identifier, timestamps, opportunity count, and SHA-256 hashes for the exact serialized model request, system prompt, and parser hints. The exact request snapshot includes email and attachment text and is therefore sensitive organizational content.

- The snapshot is written to the existing configured Supabase S3-compatible Storage bucket under `extraction-runs/`; the bucket must be private, with access limited to the worker credentials and approved administrators. Do not use a public bucket or public object URLs.
- PostgreSQL stores provenance metadata and the private object key, not the request body. The dashboard API role receives no grants on the extraction-run table.
- Snapshot retention defaults to 30 days and is configurable with `EXTRACTION_SNAPSHOT_RETENTION_DAYS` (1–365 days). The scheduled ingestion batch purges expired snapshot objects and clears their object keys while retaining hashes and run metadata.
- Purge failures are logged by run ID and exception class only; the object key remains so the next cleanup pass can retry. A cleanup pass processes at most 100 objects per batch.
- Provider retry/error logs must not include prompt text, provider response bodies, or exception messages. The extraction run records exception class only.
- Source email and attachment records have their own existing retention obligations; this extraction snapshot policy does not delete the original ingestion objects or opportunity documents.

Before enabling this workflow in a hosted environment, verify the Storage bucket is private, the worker's S3 credentials are least-privilege, the migration has been applied, and the retention setting matches the Foundation's approved data-retention policy. The 30-day default is an implementation default, not a substitute for organizational approval. Snapshots are not currently encrypted separately from the bucket's platform-level controls, and there is no staff-facing replay UI.
