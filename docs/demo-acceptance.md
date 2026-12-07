# Demo acceptance and recovery checklist

> **Document control** — Last verified: 2026-11-18 | Applicable revision: ez-v2-review baseline ca9998d51c0fc847dd3147ce6cc1106623c93fcf (no release version declared) | Audience: demo lead, service operator, QA, and Foundation reviewers | Owner: demo/service owner (named person and contact channel to be designated).

This checklist is an evidence record, not a claim that staging or production has passed. Complete it against the deployed dev-review staging build using synthetic or approved redacted data. Record the exact commit SHA and environment for every run.

## 1. Build and environment identity

- [ ] Record GitHub repository, source PR/merge commit, and deployed commit SHA.
- [ ] Confirm the deployment is from dev-review; do not use production credentials or production data.
- [ ] Confirm managed Supabase staging project, database role separation, private storage bucket, and Auth project.
- [ ] Confirm Gmail test mailbox/label and LLM provider are approved for the test data.
- [ ] Record the operator, date/time, browser/device, and any environment-specific limits.

Evidence:
- Deployed URL:
- Commit SHA:
- Supabase staging project reference (non-secret identifier only):
- Operator/date:
- Test mailbox/label:

## 2. Core demo walkthrough

- [ ] Sign in with a named test account and verify its assigned role.
- [ ] Open the Overview, Opportunities, Grant pipeline, Applications, and Reports areas.
- [ ] Search/filter/paginate opportunities; open a grant profile and inspect requirements and source-document metadata.
- [ ] Exercise the nine lifecycle stages using approved test records. Confirm sequential movement, required gates, role boundaries, and stale-version conflicts.
- [ ] Create an application for a grant/cycle; verify duplicate grant-cycle creation is rejected.
- [ ] Mark a test application submitted only after the test submission event is simulated and recorded.
- [ ] Record an approved decision with award amount; verify denied decisions do not carry an award.
- [ ] Record one or more receipts; verify cumulative receipts never exceed the award and outstanding balance is correct.
- [ ] Inspect audit history for opportunity, application, decision, and receipt changes once the audit migration is merged and applied.
- [ ] Export a report and verify amounts, dates, and spreadsheet-safe text.

## 3. Ingestion acceptance

- [ ] Seed at least five approved synthetic messages in the test Gmail label.
- [ ] Invoke the staging worker/Cron and record attempted, processed, and failed counts.
- [ ] Verify raw email and attachments are stored in the private staging bucket.
- [ ] Verify extraction results are grounded in the source, validated, and visible in the dashboard.
- [ ] Replay the same message and verify it does not create duplicate opportunities or duplicate attachments.
- [ ] Simulate a transient provider/storage failure; verify retry scheduling and that another message can still progress.
- [ ] Verify a repeated failure reaches dead-letter state and an administrator can retry it after the root cause is fixed.
- [ ] Verify the Ingestion activity summary shows pending, processing, failed, dead-letter, and last successful run values.

The repository's default batch configuration is five messages per invocation with a 240-second between-message time budget. The current Vercel configuration is daily; the hosting scheduler must be configured and capacity verified before a backlog-drain claim is made. An in-flight provider call is not preempted by the batch time budget.

## 4. Security and access acceptance

- [ ] Viewer can read permitted data but cannot mutate opportunities, pipeline stages, applications, decisions, receipts, tasks, roles, or ingestion runs.
- [ ] Contributor can perform only contributor-authorized operations.
- [ ] Grant Writer can perform grant-writer operations but cannot administer roles or retry ingestion.
- [ ] Admin-only role management and ingestion retry reject all other roles.
- [ ] Unauthenticated requests to protected endpoints return 401.
- [ ] Confirm cookies are HttpOnly, Secure in staging HTTPS, SameSite=Strict, and scoped to /api.
- [ ] Confirm deployed CSP and security headers in browser DevTools and HTTP response headers.
- [ ] Confirm Supabase RLS/table grants and private storage policies from the Supabase project.
- [ ] Confirm MFA, password policy, auth rate limits, exact redirect allow-list, and secret storage in the provider dashboards.
- [ ] Record results without copying tokens, keys, personal data, or raw email content into evidence.

## 5. Backup and recovery drill

Run only against an isolated disposable restore target, never against production.

- [ ] Confirm managed Supabase backup/PITR coverage, retention, encryption, and restore permissions.
- [ ] Take a timestamped PostgreSQL backup and record its SHA-256 hash.
- [ ] Restore into a new isolated database using the operations runbook.
- [ ] Apply/verify schema migrations, grants, and RLS; run migration validation and application tests.
- [ ] Restore the private object-storage bucket separately; verify representative object keys and metadata.
- [ ] Verify database document references resolve to restored objects.
- [ ] Record actual recovery time and the latest recoverable data timestamp.
- [ ] Confirm the restore is isolated and no production traffic or credentials were redirected.

Recovery evidence:
- Backup timestamp:
- Backup checksum:
- Restore start/end:
- Observed RTO:
- Observed RPO / latest recovered data timestamp:
- Object-storage restore evidence:
- Issues and follow-up owner:

Do not state an RPO or RTO until this drill has measured it and the Foundation has approved the target.

## 6. Observability and incident response

- [ ] Verify /api/health returns success only when the application can reach its database.
- [ ] Verify ingestion run counts and last successful run in the dashboard.
- [ ] Verify logs contain request/run identifiers and useful error categories without passwords, tokens, raw email bodies, or attachment contents.
- [ ] Identify the operator who owns failed/dead-letter triage and the escalation channel.
- [ ] Rehearse stopping the scheduled worker, preserving evidence, fixing the root cause, and safely resuming processing.
- [ ] Confirm a rollback path for the application and a separate backward-compatible database migration plan.

## 7. Demo sign-off

- [ ] All critical walkthrough items pass on the same recorded staging commit.
- [ ] No open P0 security, data-integrity, ingestion, or lifecycle defect remains.
- [ ] All known limitations are listed and approved for the demo.
- [ ] Recovery drill evidence is attached or the untested recovery limitation is explicitly disclosed.
- [ ] Demo owner and Foundation decision owner approve the evidence record.

| Area | Result (Pass/Fail/Not tested) | Evidence link | Owner | Follow-up |
| --- | --- | --- | --- | --- |
| Build and environment | | | | |
| Core walkthrough | | | | |
| Ingestion | | | | |
| Security/access | | | | |
| Backup/restore | | | | |
| Observability | | | | |
