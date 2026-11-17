# Security and privacy

This guide summarizes controls visible in the repository. It is not a security certification or confirmation of a hosted deployment's configuration.

## Trust boundaries and credentials

- The browser calls the FastAPI application and does not connect directly to PostgreSQL.
- Supabase Auth credentials establish an HTTP-only session. Production cookies must use HTTPS and `AUTH_COOKIE_SECURE=true`.
- Database URLs, Gmail OAuth refresh credentials, LLM API keys, cron secret, and storage S3 credentials are server-side secrets. Never put them in browser code or commit them.
- `SUPABASE_ANON_KEY` is a public/anon key used for Supabase Auth; it is not a substitute for database or service-role credentials.
- Opportunity content and extracted document text are processed by the configured Gemini or Ollama provider. Do not put sensitive data into a provider workflow unless approved by the organization.
- Treat grant notices, email content, requirements, and application details as organizational data. Share only through approved channels.

## Database access roles

The schema configures separate PostgreSQL logins:

- `grants_api` is used for web read paths and has read-only access to application data.
- `grants_app` is used for worker and write operations, including authenticated API mutations and scheduled ingestion.

The API separately checks each signed-in user's application role (`viewer`, `contributor`, `grant_writer`, or `admin`). Database credentials and user roles are different controls: never grant a staff member a database login to solve a UI permission issue.

## Content Security Policy

The repository does declare a Content-Security-Policy in `dashboard/vercel.json`. Its current policy defaults resources to same-origin; scripts are same-origin, styles allow inline style attributes plus Google Fonts CSS, fonts allow Google Fonts, connections are same-origin, and framing is denied. Other security headers are also configured there.

This repository configuration does not prove that a hosted deployment is currently emitting the header. Verify the response headers on the deployed URL. If a CSP warning is reported, include the exact browser console message and deployment environment; do not weaken the policy by adding broad sources or `unsafe-eval` without review.

## Access and incident reporting

Request role changes from a workspace administrator. Do not share passwords, session cookies, API keys, or credentials in screenshots or support requests. Report suspected exposure promptly through the organization's approved security contact.
