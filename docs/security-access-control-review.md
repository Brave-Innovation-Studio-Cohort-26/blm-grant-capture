# Security and access-control verification

Audit target: `ez-v2-review` (baseline commit `dc25b3cf348db846945ab8d618d30ae0dbf489fe`).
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

## Safe code improvement in this change

Added baseline browser security response headers and disabled caching for API responses. A Content-Security-Policy is intentionally not asserted because the current frontend contains inline scripts/styles; a restrictive policy would break the UI unless assets are migrated to nonce/hash-based loading.

## Findings and follow-up

1. **High — source branch is unprotected.** GitHub's branch endpoint reported `protected: false`, protection disabled, and no required status checks for `ez-v2-review`. Repository admin should enable PR-only changes, require the Tests workflow, require at least one approval (if team size permits), dismiss stale approvals, and restrict force-push/deletion.
2. **Medium — hosted Supabase RLS not verified.** Application-level role checks and separate DB credentials are visible in code, but live table grants/RLS policies and storage bucket policies require Supabase project access and must be inspected in the hosted environment.
3. **Medium — deployment secrets/config not verified.** Confirm production `AUTH_COOKIE_SECURE=true`, strong `CRON_SECRET`, exact `CORS_ORIGINS`, least-privilege API/worker DB credentials, and no service-role key in browser variables.
4. **Medium — MFA and login rate limiting are provider controls.** Confirm Supabase Auth MFA policy, password policy, breached-password protection where available, and abuse/rate limits for login.
5. **Medium — audit events are incomplete for material opportunity edits.** Existing task `13573490134` already tracks this; do not duplicate it here.
6. **Medium — no CSP yet.** Add after inline scripts/styles are removed or safely nonce/hash-managed.

## Access-control behavior to preserve

- Viewer: authenticated read-only; no opportunity/application/pipeline mutations.
- Contributor: preparation and ordinary pipeline mutations only.
- Grant Writer: qualification, fit confirmation, award decisions and application decisions.
- Admin: role administration and privileged operational actions.

The role matrix above is derived from current API rules and should be validated against Foundation-approved role policy before production sign-off.

## Acceptance still required

- CI passes the new response-header regression tests and the existing full suite.
- Admin enables branch protection and records the settings.
- Supabase owner supplies sanitized evidence of RLS/table grants and private storage policies.
- Deployment owner confirms production environment settings without sharing secret values.
- Manual verification exercises Viewer, Contributor, Grant Writer and Admin accounts against every write endpoint.
