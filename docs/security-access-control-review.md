# Security and access-control verification

> **Document control** — Last verified: 2026-12-09 | Applicable revision: current source (no live deployment verification) | Audience: security reviewers and service administrators | Owner: security/service owner (individual/contact to be designated).

Audit target: `ez-v2-review` at `5677272f336437547401b9a40ad292659c432b27` (reviewed 2026-12-09). The original code-review baseline is retained in repository history; claims below were rechecked against the current source where noted.
This is a code/configuration review, not a penetration test or hosted-provider certification.

## Verified controls

- Supabase validates the access token on authenticated requests; refresh tokens are rotated through the refresh endpoint.
- Session cookies are HttpOnly, SameSite=Strict, path-scoped to `/api`, and Secure is required outside localhost.
- CORS uses an explicit origin allow-list, credentials are enabled only for those origins, and wildcard origins are not used.
- Role hierarchy defaults missing/unknown roles to Viewer; write/review/admin checks are performed in API handlers.
- Pipeline and application mutations use a separate worker database session; ordinary API reads use the read-only API session.
- Cron ingestion requires a bearer secret of at least 32 characters and constant-time comparison.
- Database URLs require the Supabase transaction pooler, port 6543, and `sslmode=require`.
- Request models generally reject unknown fields; CSV exports neutralize formula-leading values.

## Configured response-header behavior

At the audited revision, the FastAPI `SecurityHeadersMiddleware` adds baseline browser response headers and disables caching for API responses. It does **not** add a Content-Security-Policy. Separately, `dashboard/vercel.json` declares a CSP for Vercel responses:

```text
default-src 'self';
script-src 'self';
style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;
font-src https://fonts.gstatic.com;
img-src 'self' data:;
connect-src 'self';
frame-ancestors 'none';
base-uri 'self';
form-action 'self'
```

The configured policy permits inline styles used by the interface but does not permit inline scripts. It is repository configuration, not proof the deployed site emits or successfully enforces it. The deployed page and browser console still need verification.

The FastAPI middleware and Vercel configuration now both declare `Referrer-Policy: no-referrer`. The deployed response still needs inspection to confirm the effective header and whether the hosting layer emits duplicates.

The app middleware also sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, and `Cross-Origin-Opener-Policy: same-origin`; API responses additionally receive `Cache-Control: no-store` and `Pragma: no-cache`. Vercel config independently declares CSP, X-Content-Type-Options, Referrer-Policy, X-Frame-Options, and Permissions-Policy. Existing unit tests exercise the ASGI middleware only, not Vercel's final response.

To verify a deployment, inspect both the dashboard and API response headers (for example with `curl -sS -D - -o NUL https://your-deployed-host/` and `/api/health`) and check DevTools for CSP violations. Confirm the effective Referrer-Policy and whether headers are duplicated. Repeat after changes to either Vercel configuration or app middleware. Do not treat either configured source as proof of the deployed result.

## Additional authentication and role verification

- Password login, token validation, refresh, and TOTP factor operations are proxied to Supabase Auth over HTTPS. The app derives AAL from the Supabase-validated session token and requires `aal2` for role-listing and role-changing actions. Local login rate limiting, password-strength policy, and breached-password checks remain provider/deployment responsibilities.
- Application and pipeline write helpers have explicit regression coverage for Viewer, Contributor, Grant Writer, Admin, missing-role, and unknown-role cases in `dashboard/tests/test_access_control_matrix.py`. This is unit evidence only; live role testing remains required.
- The retry endpoint has separate admin-only regression coverage. Role changes are append-only audit events; the database migration also reasserts role-table RLS/grants and prevents removal or demotion of the last Admin. Hosted Supabase role grants, RLS, storage policies, MFA policy, and rate limits are not inspectable from repository code.

## Findings and follow-up

1. **High — branch protection remains unverified.** A fresh GitHub API read of `ez-v2-review` protection settings was denied to the connected integration (HTTP 403), so the earlier 2026-11-17 report that protection was disabled cannot be treated as current evidence. A repository administrator must inspect the live settings and, if needed, require PR-only changes, the Tests workflow, an approval where team size permits, dismissal of stale approvals, and restrictions on force-push/deletion.
2. **Medium — hosted Supabase RLS not verified.** Application-level role checks and separate DB credentials are visible in code, but live table grants/RLS policies and storage bucket policies require Supabase project access and must be inspected in the hosted environment.
3. **Medium — deployment secrets/config not verified.** Confirm production `AUTH_COOKIE_SECURE=true`, strong `CRON_SECRET`, exact `CORS_ORIGINS`, least-privilege API/worker DB credentials, and no service-role key in browser variables.
4. **Medium — hosted Auth policy remains unverified.** Confirm Supabase Auth MFA assurance policy, password policy, breached-password protection where available, and abuse/rate limits for login. The repository implements the TOTP flow and AAL2 check but cannot verify that production accounts are enrolled or the deployed Supabase project has the intended policy.
5. **Medium — audit events are incomplete for material opportunity edits.** Existing task `13573490134` already tracks this; do not duplicate it here.
6. **Medium — deployed CSP and response-header precedence unverified.** CSP exists in Vercel config but is not emitted by FastAPI middleware. Verify the deployed CSP, its compatibility, duplicate/overridden headers, and the effective Referrer-Policy before sign-off. Revisit inline asset policy if the frontend changes.

## Implemented access-control matrix

| Role | Current implementation |
| --- | --- |
| Viewer | Authenticated read/export; no opportunity, application, or pipeline mutations |
| Contributor | Viewer capabilities plus add/edit opportunities, manage tasks, create/update applications, and ordinary later-stage transitions |
| Grant Writer | Contributor capabilities plus fit confirmation, qualification, grant award outcomes, application decisions, and payment receipts |
| Admin | Grant Writer capabilities plus role administration, legacy import, and failed/dead-letter ingestion retry |

This matrix is derived from current API checks, not a Foundation-approved policy. Validate it with the Foundation decision owner before production sign-off. The dashboard does not show a staff-facing role-management or ingestion-retry screen; those are protected API operations.

## Acceptance still required

- CI passes the AAL2, role-audit, last-admin, response-header regression tests, and the existing full suite.
- Admin enables branch protection and records the settings.
- Supabase owner supplies sanitized evidence of RLS/table grants and private storage policies.
- Deployment owner confirms production environment settings without sharing secret values.
- Manual verification exercises Viewer, Contributor, Grant Writer and Admin accounts against every write endpoint.
- Manual staging verification enrolls a TOTP factor, proves AAL1 role management is denied, proves AAL2 role management succeeds, and tests concurrent final-admin demotion/removal attempts.
- Deployment owner inspects dashboard and API headers, including the CSP and conflicting Referrer-Policy values, and records browser-console compatibility results.


## Re-verification record — 2026-12-09

The following repository evidence was rechecked against `ez-v2-review` at `5677272f336437547401b9a40ad292659c432b27`:

- `dashboard/app/api/auth.py`: Supabase Auth requests use HTTPS outside localhost; session cookies are HttpOnly, SameSite=Strict, scoped to `/api`, and require Secure cookies outside localhost. Session assurance is derived from the Supabase-validated access-token claim.
- `dashboard/app/core/security.py`: the ASGI middleware sets nosniff, frame denial, no-referrer, Permissions-Policy, and same-origin opener policy; API responses receive no-store/no-cache. It does not set CSP.
- `dashboard/tests/test_access_control_matrix.py`: regression tests exercise contributor and grant-writer application gates and the pipeline minimum-role matrix, including missing and unknown roles.
- `dashboard/vercel.json`: the separately configured CSP and response headers remain deployment configuration; repository inspection cannot establish the effective hosted response.
- `dashboard/supabase/migrations/20261130_auth_role_hardening.sql`: the migration is present in the audited tree. Its presence does not prove it has been applied to the hosted Supabase project.

The GitHub API denied the connected integration access to the branch-protection endpoint (HTTP 403). Consequently, this review does not claim branch protection is enabled or disabled. No live Supabase project, production secrets, hosted response headers, or authenticated multi-role staging environment was available for this re-verification.

### Evidence classification

| Area | Repository evidence | External verification still required |
| --- | --- | --- |
| Authentication/session handling | Auth implementation and regression tests | Hosted Supabase Auth settings and real account/session checks |
| API role enforcement | Role matrix tests and API authorization helpers | Manual tests against deployed endpoints with separate accounts |
| Database privilege boundary | Schema and hardening migration | Applied migration, live RLS, grants, and storage policies |
| Browser security headers | FastAPI middleware and Vercel config | Effective deployed headers and browser CSP console |
| Branch protection | Not readable by connected integration | Repository administrator confirmation |

This re-verification is not a penetration test, independent security assessment, or production sign-off.
