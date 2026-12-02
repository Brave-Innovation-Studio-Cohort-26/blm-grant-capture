# Security and privacy

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (repository configuration checked; no live deployment verification) | Audience: Foundation users, administrators, and technical owners | Owner: security owner (individual/contact to be designated).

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

The application delegates password verification, token validation, and refresh-token rotation to Supabase Auth. The repository does not implement its own login rate limiter, MFA enrollment, password policy, or breached-password checks. These must be configured and verified in the managed Supabase Auth project; do not assume they are enabled from the presence of the login endpoint.

Before demo sign-off, the Supabase project owner should provide sanitized evidence of:
- MFA policy and which staff accounts are enrolled or required to enroll.
- Password policy and breached-password protection settings, where supported.
- Auth rate limits and abuse controls for password login and token refresh.
- Redirect URL allow-list and email-confirmation policy appropriate to the organization.

The API's logout route clears both HttpOnly session cookies even when the access token has expired or Supabase Auth is temporarily unavailable. A valid access token is sent to Supabase's logout endpoint for provider-side revocation when possible; clearing browser cookies alone does not prove that a copied token has been revoked.

Role assignment is Admin-only. The API prevents an administrator from demoting their own account and refuses to demote or remove the last remaining administrator. Material role changes are recorded in the audit log with the acting administrator, target user, and old/new roles. The database lock serializes concurrent administrator demotions. These safeguards apply to changes made through this API; administrators with direct database-owner access can still bypass application controls and must be governed separately.

The repository has automated unit coverage for cookie flags, token refresh behavior, missing/expired sessions, and application/pipeline role helpers. S1-T6 adds regression coverage for last-admin protection, self-demotion, role-change audit records, and no-op assignments. This does not replace live tests with real Supabase users.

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
