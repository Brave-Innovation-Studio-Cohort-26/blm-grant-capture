# Demo acceptance and recovery checklist

> **Document control** — Last verified: 2026-11-18 | Applicable revision: `139853a` (source baseline checked; no product release is declared) | Audience: demo owner, presenter, QA, and service operators | Owner: demo/release owner (named owner and contact to be assigned).

## How to use this checklist

This is an acceptance record, not proof that the listed checks have passed. Mark an item complete only when its evidence has been captured for the specific environment and commit being demonstrated. Record **Not applicable** with a reason; do not silently skip a check.

For each run, record:

- Environment and dashboard URL:
- Source branch / deployed commit SHA:
- Run date and time (include timezone):
- Presenter and role:
- Technical owner:
- Evidence location (approved, access-controlled):
- Overall result: Not started / Pass / Pass with exceptions / Blocked

Do not place secrets, session cookies, private email content, or sensitive personal information in evidence.

## P0 — Demo environment and data safety

- [ ] Demo environment is identified and is separate from production data.
- [ ] Environment owner confirms the database and storage targets.
- [ ] Presenter account is provisioned with the intended role; role access is tested.
- [ ] No real child, family, applicant, donor, or confidential funder information is exposed.
- [ ] Every synthetic record is visibly marked **DEMO — SYNTHETIC**.
- [ ] Synthetic funders, opportunities, deadlines, applications, awards, decisions, and receipts are not represented as real.
- [ ] Demo data is internally consistent: application cycles, submitted dates, decisions, award amounts, and receipts agree.
- [ ] Receipt examples belong to approved/funded applications and aggregate receipts do not exceed the award.
- [ ] No reset or cleanup command can target a shared or production database.
- [ ] A safe fallback (approved screenshots or offline walkthrough) is available.

**Evidence:** environment identifier, sanitized account/role confirmation, data review, and approved screenshot set.

## P0 — Foundation walkthrough

Use [the Foundation demo walkthrough](foundation-demo-guide.md).

- [ ] Presenter can explain the Foundation problem and intended value in one minute.
- [ ] Overview loads and the presenter can identify the main dashboard areas.
- [ ] Opportunities list search, filters, pagination, and detail view work.
- [ ] Presenter can explain source verification and the limits of source-document filename display.
- [ ] Grant pipeline displays the lifecycle stages and relevant counts/filters.
- [ ] Presenter can show a prepared opportunity at the intended stage.
- [ ] Application record and preparation status are visible.
- [ ] Submitted status is explained accurately: it records the team's action and does not transmit the application.
- [ ] Award decision and awarded amount are shown only with a valid prepared record.
- [ ] Receipt example, if shown, passes application/award/amount/date integrity checks.
- [ ] Tasks, audit history, or portfolio reporting are demonstrated only where the presenter role has access.
- [ ] CSV export is tested if it is part of the walkthrough.
- [ ] Presenter does not describe unapproved Grant Setup, Grant Activation, or Stewardship gates as Foundation policy.
- [ ] Walkthrough completes within the agreed meeting time.
- [ ] Presenter can answer or safely defer questions about limitations and unverified integrations.

**Evidence:** dated screenshots or a rehearsal record, test record identifiers (synthetic only), and issue list.

## P1 — Application and workflow smoke checks

- [ ] Sign-in and sign-out work with the demo account.
- [ ] Viewer cannot perform write actions.
- [ ] Contributor, Grant Writer, and Admin permissions match the approved demo role matrix.
- [ ] Opportunity detail and pipeline navigation work.
- [ ] A permitted transition succeeds with valid data.
- [ ] An invalid or unauthorized transition is rejected with a useful message.
- [ ] Application creation/update works with a disposable demo record.
- [ ] Submitted application requires the appropriate submission date/state.
- [ ] Award decision requires a submitted application and valid award amount when approved.
- [ ] Receipt creation rejects invalid dates, unsupported application states, and totals exceeding the award.
- [ ] Audit history is visible to the intended role and shows the expected event.
- [ ] Portfolio report filters and CSV output are consistent with the prepared records.

**Evidence:** test results and sanitized screenshots/API responses. Do not use production records to test mutations.

## P1 — Ingestion demonstration (separate from core walkthrough)

- [ ] Gmail OAuth and label access are confirmed by the authorized integration owner.
- [ ] The live provider acceptance run has been completed with an approved test mailbox/message set.
- [ ] The configured batch size and time budget are recorded.
- [ ] The scheduled invocation frequency and host runtime limits are verified in the actual hosting environment.
- [ ] Each test message has a traceable ingestion run result.
- [ ] Extraction output is compared with source notice facts.
- [ ] Attachment storage is private and expected objects are present.
- [ ] Retry and dead-letter behavior are exercised with controlled test failures.
- [ ] Backlog monitoring and operator escalation are documented.

**Important:** repository configuration currently specifies a daily Vercel Cron schedule at 07:00 UTC. The ingestion endpoint supports a bounded batch (default up to five messages and a 240-second time budget), but repository configuration alone does not prove the schedule is deployed or active. Do not claim live ingestion acceptance until it has been run and evidenced.

## P1 — Hosting and operational readiness

- [ ] Hosting platform decision is recorded by the project owner.
- [ ] Staging is deployed separately from production.
- [ ] Deployed commit SHA matches the reviewed source commit.
- [ ] Required environment variables are configured without exposing their values.
- [ ] Supabase Cloud project, database pooler, Auth, and private storage settings are verified.
- [ ] Health endpoint responds successfully.
- [ ] Browser console and network panel show no blocking CSP/CORS/authentication errors.
- [ ] Effective response security headers are checked on the deployed dashboard and API.
- [ ] Scheduled ingestion is enabled only after the scheduler and runtime limits are verified.
- [ ] Logs, failure visibility, restart behavior, and escalation ownership are tested.
- [ ] Database backup coverage and private object-storage backup coverage are confirmed separately.

**Important:** Vercel configuration exists in the repository. Coolify has been discussed as a possible alternative, but no hosting decision or deployment should be inferred from this checklist.

## P1 — Recovery and rollback

- [ ] Database backup procedure and retention are confirmed with the Supabase project owner.
- [ ] Object-storage backup/restore procedure is confirmed separately from PostgreSQL backup.
- [ ] A restore has been performed into an isolated disposable target.
- [ ] Restored schema/migrations, grants, RLS, representative records, and storage references are verified.
- [ ] Application smoke tests pass against the isolated restore.
- [ ] Recovery owner, escalation route, RPO, and RTO are documented.
- [ ] Rollback procedure is understood by the deployment owner.
- [ ] Scheduled ingestion can be paused in the hosting environment and verified stopped.

**Do not mark recovery complete based only on the existence of a written backup command. A successful isolated restore is required.**

## P2 — Foundation policy and sign-off

- [ ] Foundation decision owner is identified.
- [ ] Nine-stage lifecycle and allowed paths are confirmed.
- [ ] Grant Setup requirements are approved.
- [ ] Grant Activation requirements are approved.
- [ ] Stewardship and closeout expectations are approved.
- [ ] Role and approval authority matrix is approved.
- [ ] Exception and backward-transition policy is approved.
- [ ] Audit/evidence expectations are approved.
- [ ] Outstanding decisions are assigned owners and due dates.

See [Grant lifecycle requirements review](grant-lifecycle-requirements-review.md). That document is a proposal until the Foundation records approval.

## Final demo decision

- [ ] **Ready:** all P0 items pass and no unresolved issue would mislead the audience or expose data.
- [ ] **Ready with exceptions:** P0 items pass; each exception is documented and the presenter has an approved fallback.
- [ ] **Blocked:** any P0 safety, access, or core walkthrough item fails.

**Decision:**  
**Decision owner:**  
**Date/time:**  
**Environment / commit SHA:**  
**Exceptions and fallback:**  
**Evidence location:**  
**Follow-up owner and due date:**

A successful presentation is not proof of production readiness. Record staging, ingestion, security, backup/restore, and policy acceptance separately.
