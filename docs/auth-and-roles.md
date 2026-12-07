# Authentication and team roles

> **Document control** — Last verified: 2026-11-30 | Applicable revision: current source | Audience: service administrators and team members | Owner: service owner (individual/contact to be designated).

This guide covers account onboarding and application roles. Supabase Auth is the identity provider; the application keeps authorization roles in `grants.user_roles`. A role is not a database login.

## Role permissions

| Role | Permissions |
| --- | --- |
| Viewer | Read-only access |
| Contributor | Viewer permissions plus routine grant-record and task changes |
| Grant Writer | Contributor permissions plus fit confirmation, qualification, and award decisions |
| Admin | Grant Writer permissions plus role administration, legacy import, and ingestion retry |

Users without a `grants.user_roles` row, and rows containing an unrecognized role, are treated as Viewers. Role assignment never grants a person direct database access.

## Invite and provision team members

1. Invite or create the account in the Supabase project's **Authentication → Users** area. Apply the organization's email-confirmation and invitation process.
2. Ask the user to sign in to the dashboard and complete authenticator enrollment if they will administer roles.
3. Find the user's Supabase Auth UUID in the Users area. Verify the email and UUID with the user before assigning access.
4. An existing Admin with an AAL2 session assigns the least-privilege role using `POST /api/pipeline/roles`:

   ```json
   { "user_id": "SUPABASE-AUTH-USER-UUID", "role": "contributor" }
   ```

   The supported role values are `viewer`, `contributor`, `grant_writer`, and `admin`. To remove an explicit role row and return that person to the default Viewer role, send `"role": null`.
5. Verify the assignment with `GET /api/pipeline/roles` as an AAL2 Admin. Role changes are recorded in the append-only audit history and can be filtered with `GET /api/pipeline/audit-events?entity_type=user_role`.

The initial Admin must be bootstrapped by a database owner after applying the schema and migrations, because no Admin exists yet to call the role-management API:

```sql
INSERT INTO grants.user_roles (user_id, role)
VALUES ('SUPABASE-AUTH-USER-UUID', 'admin');
```

Do not remove or demote the last Admin. The API checks this before writes, and the database trigger serializes role removals and rejects the final-admin change even when changes race.

## Password, cookies, and sessions

- Configure Supabase Auth password policy, email confirmation, sign-in restrictions, and abuse/rate limits in the Supabase project. Do not treat application validation as a substitute for provider password policy.
- In production, set `AUTH_COOKIE_SECURE=true` and serve the dashboard only over HTTPS. The app stores Supabase access and refresh tokens in HttpOnly, SameSite=Strict, `/api`-scoped cookies.
- Supabase validates access tokens on authenticated API requests. Expired access tokens are refreshed through Supabase Auth; invalid or revoked sessions are rejected.
- Keep the anon key and database URLs in server configuration. Never put a database password, service-role key, access token, refresh token, or MFA secret in browser code or support tickets.

## Enroll and use administrator MFA

The dashboard supports TOTP authenticator enrollment and challenge verification through Supabase Auth:

1. Sign in, open **Opportunities**, and choose **Set up an authenticator** in the Authenticator security panel.
2. Scan the displayed QR code with an approved authenticator app. The setup key is shown for manual entry if QR scanning is unavailable; treat it as a secret and do not save or share it.
3. Enter the current six-digit code and verify it. The app completes the Supabase challenge and verification flow and replaces the session cookies with the resulting AAL2 session.
4. On subsequent sign-ins, enter a code from the enrolled authenticator when prompted. Role-listing and role-changing endpoints require both the Admin role and a current AAL2 session.

An un-enrolled Admin can still use ordinary application features, but cannot list or change roles until MFA is enrolled and verified. Keep at least two enrolled, tested Admin accounts where organizational policy permits; the database prevents removal of the final Admin role but cannot recover a lost authenticator.

## Verify permissions

Before granting production access, test with separate Supabase accounts for each role:

- Unauthenticated requests are denied.
- Viewer write attempts return `403`.
- Contributor award-decision attempts return `403`.
- Grant Writer role-management attempts return `403`.
- Admin role-management requests with AAL1 return `403`; with AAL2 they succeed.
- Unknown or missing roles behave as Viewer.
- Attempting to remove or demote the last Admin returns `409` and produces no role change.
- Successful role creation, update, and removal each produce a `user_role` audit event.

Automated tests cover the application authorization paths. They do not prove that hosted Supabase table grants, RLS, Auth MFA policy, or deployment secrets are correct.

## Production checklist

- Apply `dashboard/supabase/schema.sql` and all migrations in order, including `20261130_auth_role_hardening.sql`.
- Confirm `grants_app` has only the required backend role-management privileges, `grants_api` can only read roles, and no browser-facing database role can manage `grants.user_roles`.
- Verify that RLS is enabled on `grants.user_roles` and that the only policies are backend `grants_app` access and read-only `grants_api` access.
- Confirm production cookies are Secure, CORS origins are exact, and secrets are configured server-side.
- Enroll and test administrator MFA, verify an AAL1 Admin is denied role management, then verify an AAL2 Admin can perform role changes.
- Confirm audit history is append-only and the last-admin trigger is present. Exercise the migration validation against a dedicated staging/test database.
- Review Supabase MFA, password, email-confirmation, and abuse-control settings in the hosted project. Record sanitized evidence; never include secret values.
