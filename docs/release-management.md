# Release management and operational readiness

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `b37f007` (documentation baseline; verify the deployed environment separately) | Audience: release managers, service operators, reviewers, and project owners | Owner: release owner (named individual/contact to be designated).

This runbook defines the minimum evidence and handoffs for a release. It does not assert that staging or production is configured, that a backup has been tested, or that a person has accepted an operational role. Complete the release record for each deployment.

## Roles that must be assigned

Before a production release, record named people and an approved contact route for each role. One person may hold more than one role if the organization approves it.

| Role | Responsibility | Assignment |
| --- | --- | --- |
| Release owner | Go/no-go decision, release record, coordination | To be assigned |
| Technical deployer | Deploy, verify, and execute rollback | To be assigned |
| Database/storage owner | Migrations, backup coverage, restore coordination | To be assigned |
| Security contact | Triage suspected exposure and access incidents | To be assigned |
| Foundation workflow owner | Confirm user-facing workflow and policy acceptance | To be assigned |
| Support contact | Receive user reports and route incidents | To be assigned |

Do not publish personal contact details in a public repository unless the organization has explicitly approved them. Link to an approved internal contact directory when available.

## Release readiness gate

A release owner should not approve production deployment until each applicable item has evidence.

- [ ] Change scope and target environment are recorded.
- [ ] PR review is complete; CI passes on the exact commit being released.
- [ ] Database migrations are reviewed for forward compatibility and data preservation.
- [ ] Required environment variables and secret references are verified in the target environment without exposing values.
- [ ] Authentication, role authorization, MFA-sensitive admin operations, and RLS behavior are covered by tests or a documented manual verification.
- [ ] Ingestion/Cron configuration, provider credentials, batch limits, and storage dependencies are understood.
- [ ] Backup coverage for PostgreSQL **and** private attachment storage is confirmed with the service owners.
- [ ] Restore procedure and recovery objectives (RPO/RTO) have been agreed; last restore test evidence is recorded.
- [ ] Health, login, opportunity read, pipeline, and a controlled ingestion smoke test pass where those features are enabled.
- [ ] Monitoring and alert destinations are known and someone is assigned to respond.
- [ ] User-facing documentation and changelog are updated for behavior changes.
- [ ] Rollback trigger, deployer, and data/migration implications are understood.
- [ ] Foundation workflow owner accepts user-visible changes and confirms any policy dependencies.

If an item is not applicable, record why. If evidence is unavailable, record the risk and obtain an explicit release-owner decision; do not silently mark it complete.

## Deployment sequence

1. Confirm the release commit and target environment. Prefer staging before production.
2. Review the change summary, CI results, migration plan, and known risks.
3. Confirm a current recoverable backup and the separate storage-object recovery path.
4. Confirm pending migrations are backward-compatible. Vercel production builds apply them automatically before the new version goes live; see [Automatic database migrations](deployment.md#automatic-database-migrations).
5. Deploy the application to the target environment.
6. Verify health, authentication, role-specific access, core grant workflows, reporting, and any changed integration.
7. For ingestion changes, run a controlled test and inspect run status, attachment object references, and retry behavior. Avoid sending real or sensitive message content to logs or tickets.
8. Confirm scheduled jobs are active and observe at least one expected invocation before declaring scheduled processing healthy.
9. Record deployment time, commit, environment, operator, verification evidence, and any follow-up work.
10. Notify the approved stakeholder/support channels.

## Rollback and recovery decision

Rollback the application deployment when a release causes a reproducible critical regression and the previous application version is safe with the current schema. Do not assume an application rollback reverses a database migration.

Before reversing or restoring data:

- Stop or pause scheduled ingestion through the hosting provider and verify it is actually paused.
- Preserve the current database and storage state for investigation.
- Determine whether new writes occurred after deployment and whether they can be preserved.
- Have the database/storage owner approve the restore target and recovery point.
- Restore database and private storage consistently when attachment references or email provenance are involved.
- Verify migrations, roles, grants, RLS policies, health, authentication, and representative records on an isolated target before cutover.
- Obtain release-owner approval before reconnecting users or re-enabling scheduled jobs.

Use the detailed [Operations runbook](operations.md) for the PostgreSQL dump/restore template, ingestion retry procedure, and recovery sequence. A database dump alone is not a complete backup of private attachment objects.

## Incident handling

Treat these as incidents requiring prompt triage:

| Signal | Initial response |
| --- | --- |
| Suspected credential, token, or private-data exposure | Restrict access, preserve evidence, notify the security contact; rotate affected secrets through approved provider controls. |
| Authentication or authorization bypass | Disable the affected path or deployment if necessary; preserve audit evidence; involve security and service owners. |
| Ingestion backlog or repeated provider/storage failures | Check Cron activation, run states, provider status, and storage availability; avoid blind retry loops. |
| Database unavailable or data integrity concern | Stop risky writes/jobs, preserve state, involve database owner; do not improvise production restores. |
| User workflow or reporting defect | Capture a sanitized reproduction, affected role, record identifier where permitted, and deployed commit; route to support/release owner. |

Do not place passwords, access tokens, session cookies, OAuth refresh tokens, email bodies, attachments, or sensitive child/family information in issue trackers or logs. Record only the minimum metadata needed for investigation.

## Release record template

Copy this section into the approved release/change record for each deployment.

| Field | Value |
| --- | --- |
| Release/version | |
| Commit SHA / PRs | |
| Environment | |
| Release owner / deployer | |
| Deployment date and time (timezone) | |
| CI run and result | |
| Migration(s) applied | |
| Backup evidence and storage coverage | |
| Smoke-test evidence | |
| Cron/integration verification | |
| Known risks / exceptions and approver | |
| Rollback trigger and plan | |
| Outcome / follow-up owner | |

## Recovery objectives and evidence

The repository does not define approved RPO or RTO values, Supabase backup retention, object-storage backup coverage, monitoring retention, or named on-call coverage. The service owner and Foundation project owner must set these explicitly. Until then, do not promise a recovery time or claim that a backup is restorable.

A restore test should record the source backup timestamp, database and storage coverage, isolated target, duration, validation results, gaps, and approver. Test restoration without overwriting production.
