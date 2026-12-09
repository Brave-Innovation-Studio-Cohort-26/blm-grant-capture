# Documentation quality audit

> **Audit date:** 2026-12-09  
> **Audit target:** `ez-v2-review`  
> **Audit branch:** `docs/documentation-quality-audit`  
> **Scope:** Repository documentation and selected implementation/configuration files used to verify documentation claims.  
> **Status:** Findings and remediation plan; no product code or existing documentation has been changed by this audit.

## Executive assessment

The repository has a strong documentation foundation: a central index, separate user and developer material, architecture and API references, security guidance, operational runbooks, workflow guides, and demo acceptance checklists.

The primary risks are documentation drift and incomplete governance, not a lack of document volume. In particular, ingestion batch behavior is described inconsistently across several guides. The implementation's scheduled route calls `run_batch()` and the settings default to a batch size of five, while the scheduled-message module's docstring still says one message and several documents describe one-message processing. Documentation must be aligned to the code and then verified with tests.

**Qualitative maturity estimate:** 7.2/10. This is an editorial engineering assessment, not an automated benchmark or certification.

## Priority findings

### P0 — Correct contradictory ingestion capacity claims

The following statements conflict:

- `dashboard/app/api/cron.py` calls `run_batch()`.
- `dashboard/app/orchestration/process_scheduled_message.py` implements `run_batch()`, with a configurable count limit and time budget; `dashboard/app/core/config.py` defaults `GMAIL_BATCH_SIZE=5` and `GMAIL_BATCH_TIME_BUDGET_SECONDS=240`.
- The same orchestration module's module docstring says “at most one Gmail message per scheduled invocation,” and it also retains a separate `run_one_message()` function.
- `README.md` first describes a bounded batch of up to five, but its end-to-end sequence later says the scheduled invocation requests one-message ingestion.
- `docs/api.md` describes up to five in its endpoint overview and mutation table, but its common-endpoints section says at most one.
- `docs/deployment.md`, `docs/troubleshooting.md`, and parts of the operational explanation describe one-message processing.
- `docs/architecture.md`, `docs/local-development.md`, and `docs/operations.md` describe bounded batches of up to five.

**Required action:** Confirm the intended production route behavior with the implementation owner and tests. If `run_batch()` is the intended scheduled behavior, update the stale docstrings and all one-message statements. State both the per-invocation batch limit and the current daily schedule separately. Do not claim that five messages/day is a hard ceiling if the hosting schedule or batch settings can be changed. Verify deployed scheduler configuration separately.

### P0 — Update stale document-control metadata

Many guides still identify 2026-11-17 and source revision `851b648`, while other documents were verified on 2026-11-25 or 2026-11-30. Some use “current source” without a concrete revision. The audit confirms this is inconsistent within the same documentation set.

**Required action:** After content corrections, update each touched document's verification date and exact commit SHA. Establish a repeatable policy for what “Last verified” means. Do not bulk-update dates on documents that have not actually been rechecked.

### P0 — Assign accountable document owners

The following guides use placeholder ownership such as “individual/contact to be designated”: architecture, local development, API, deployment, operations, contributing, quick start, user guide, workflows, troubleshooting, security, and demo materials.

**Required action:** Assign roles or named maintainers and approved contact routes. A role-based owner is acceptable where a person changes; avoid leaving the owner field as a permanent placeholder.

### P1 — Correct deployment header description

`docs/deployment.md` says the Referrer-Policy differs between Vercel and FastAPI. The inspected implementation currently sets `no-referrer` in both `dashboard/vercel.json` and `dashboard/app/core/security.py`. The security-and-privacy and security-review documents already reflect this aligned source configuration.

**Required action:** Remove the stale conflict statement from the deployment runbook. Retain the important caveat that the effective hosted response must still be checked because source configuration is not deployment evidence.

### P1 — Improve local setup reproducibility

`docs/local-development.md` is a useful developer guide and includes prerequisites, environment variables, database migration instructions, local API startup, worker execution, and branch workflow. However, its database section is very brief and does not provide a reliable, self-contained clean local setup or safe seed/reset flow.

**Required action:** Document a safe disposable PostgreSQL setup, schema/migration validation, synthetic seed data (if supported), test commands, expected health/API results, and explicit safeguards against shared/production databases. Separate “API-only local development” from optional Gmail/LLM/storage integration setup. Verify whether `.env.example` exists and make the documented copy command match the repository.

### P1 — Align API reference with OpenAPI and route implementation

`docs/api.md` is detailed and includes authentication, examples, lifecycle behavior, permissions, applications, receipts, ingestion, reporting, and common errors. FastAPI exposes `/docs` and `/openapi.json`, which is a good foundation. However, manual endpoint tables and response examples can drift. The guide also repeats the contradictory one-message cron statement.

**Required action:** Use the generated OpenAPI schema as the source for endpoint paths, methods, parameters, request/response schemas, and status codes. Keep human-authored role and workflow explanations alongside it. Add a CI check or generated reference process that detects API drift.

### P1 — Clarify product behavior versus policy and hosted acceptance

The user guides, glossary, demo guide, and lifecycle requirements review generally do a good job separating implemented behavior from Foundation policy that still needs approval. Preserve this distinction. Demo acceptance also correctly says checklist items are evidence records, not proof of completion.

**Required action:** Keep the policy boundary explicit, and link every pending decision to an owner and approval state. Do not mark live Gmail, Supabase, hosting, MFA, backup, or restore steps as verified based solely on repository configuration or unit tests.

### P2 — Improve screenshots and visual user support

`docs/quick-start.md` explicitly notes that verified screenshots are not yet included because an authenticated staging environment was unavailable.

**Required action:** Once a safe staging/demo environment exists, add redacted screenshots or annotated UI references for the common user tasks and role-specific screens. Keep screenshots tied to a verified UI revision and remove them when labels or workflows change.

### P2 — Strengthen release notes and documentation CI

`CHANGELOG.md` has an Unreleased section and a historical entry, but the Unreleased notes are broad and do not provide a clear feature-level summary of the current product changes. The inspected `.github/workflows/test.yml` runs backend, migration, frontend, Playwright, responsive, and accessibility checks, but no documentation-specific validation step was present in that workflow.

**Required action:** Adopt a consistent release-note format and add CI checks for Markdown linting, internal relative links, required document-control metadata, and API/OpenAPI drift. Avoid brittle checks that force meaningless date changes.

## File-by-file audit

Status meanings:
- **Keep** — structure/content is useful; maintain it.
- **Correct** — factual inconsistency or stale content needs correction.
- **Improve** — content is sound but incomplete for the intended audience.
- **Verify** — must be checked against the live environment, owner decision, or current implementation before being treated as operational fact.

| File | Assessment | Required action |
|---|---|---|
| `README.md` | Keep / Correct | Strong overview and navigation. Reconcile the five-message batch description with the later one-message sequence. Verify repository tree and environment-file examples against actual files. Keep deployment caveats. |
| `docs/README.md` | Keep / Improve | Good audience-based index and governance expectations. Add a short contributor section explaining how to update docs and link to the audit/standards. Assign a real documentation owner. |
| `docs/architecture.md` | Keep / Correct | Good Mermaid flow, components, trust boundaries, retry/capacity notes. Remove duplicated schedule-verification sentence; align the scheduled route and module description with the confirmed batch behavior; update revision metadata. |
| `docs/local-development.md` | Improve / Verify | Useful prerequisites and environment inventory. Expand clean database setup, seed/reset safety, expected outputs, and minimal API-only startup. Verify `.env.example` and all commands on a clean Windows and Linux/macOS environment. |
| `docs/api.md` | Keep / Correct | Strong endpoint and permission coverage. Fix the one-message claim; compare endpoint tables and examples with generated OpenAPI and route code; add drift detection. |
| `docs/testing.md` | Keep / Verify | Good backend, PostgreSQL, frontend, Playwright, accessibility, and CI instructions. Verify all commands from a clean checkout and clarify required local tools/versions. Python 3.13/3.14 support is correctly described as provisional pending successful matrix runs. |
| `docs/contributing.md` | Keep / Improve | Good branch, test, migration, security, and PR checklist. Add explicit documentation contribution rules, style/structure guidance, owner expectations, and doc CI commands. |
| `docs/deployment.md` | Correct / Verify | Correct the stale one-message claim and stale Referrer-Policy conflict. Add an environment-specific release record template and clarify the current hosting decision versus repository Vercel configuration. Verify actual deployed schedule and headers. |
| `docs/operations.md` | Keep / Verify | Strong ingestion retry, storage, backup/restore, and escalation guidance. Reconcile capacity wording with implementation. Convert generic RPO/RTO advice into owner-approved values only when decided; keep backup claims conditional until Supabase settings are evidenced. |
| `docs/troubleshooting.md` | Correct / Improve | Useful symptom/action table. Correct the daily one-message explanation to the confirmed batch behavior. Add diagnostic steps for batch size/time budget, backlog, import failures, and API health without exposing sensitive data. |
| `docs/user-guide.md` | Keep / Verify | Good role-aware product guide and honest limitations. Verify every UI label/action against the current dashboard and add screenshots after staging is available. |
| `docs/quick-start.md` | Keep / Verify | Useful first-ten-minutes guide. Add verified screenshots and support contact path when available. Verify role descriptions and current UI labels. |
| `docs/workflows/review-and-qualify.md` | Keep / Verify | Clear step-by-step user workflow and policy caveats. Verify UI controls and required fields against current API/UI; keep policy approval status visible. |
| `docs/workflows/applications-and-awards.md` | Keep / Verify | Good separation of requested, awarded, and received amounts and clear “does not submit to funder” caveat. Verify all application status/receipt rules against implementation and Foundation-approved procedures. |
| `docs/workflows/reporting.md` | Keep / Verify | Concise report/export instructions. Verify labels, filters, and CSV behavior against the current dashboard. Add a sample report screenshot or output once safe. |
| `docs/glossary.md` | Keep / Verify | Useful lifecycle and data terminology. Preserve the distinction between legacy status and lifecycle stage. Confirm terminology with Foundation owners as policy decisions are approved. |
| `docs/auth-and-roles.md` | Keep / Verify | Detailed account provisioning, AAL2/MFA, last-admin safeguards, and permission verification. Confirm Supabase Auth project settings and live role behavior separately; maintain least-privilege role matrix with code changes. |
| `docs/security-and-privacy.md` | Keep / Verify | Strong trust-boundary, credential, role, CSP, and response-header explanation. Source header table is now aligned. Retain explicit hosted verification caveats and update test evidence when security controls change. |
| `docs/security-access-control-review.md` | Keep / Verify | Useful code/configuration review with clear limits; not a penetration test. Update baseline commit and retest claims after each material security change. |
| `docs/bulk-grant-import.md` | Keep / Verify | Detailed supported formats, CSV contract, preview/commit, deduplication, authorization, and Supabase persistence. Verify limits, columns, migration name, and UI behavior against current importer code and migration tests. Keep provider data-handling warning. |
| `docs/foundation-demo-guide.md` | Keep / Verify | Strong presenter narrative and guardrails against overclaiming. Refresh UI steps, demo environment, and example data against the actual rehearsal build. |
| `docs/demo-acceptance.md` | Keep / Verify | Strong evidence-driven checklist covering data safety, workflow, ingestion, and operations. Store completed run records separately with environment, commit, timestamp, and evidence location. |
| `docs/grant-lifecycle-requirements-review.md` | Keep / Verify | Important decision document that correctly labels proposed rules as unapproved policy. Track decisions, approvers, and resulting implementation links; do not present draft requirements as policy. |
| `docs/templates/grant-finder-import-template.csv` | Keep / Verify | Useful header-only template. Add automated tests that its columns remain synchronized with importer-supported fields and examples. |
| `CHANGELOG.md` | Improve | Use dated release sections and concise user-visible/technical changes. Link significant changes to PRs or release tags and identify migration/configuration implications. |
| `.github/workflows/test.yml` | Improve | Existing tests are substantial. Add documentation lint/link/metadata checks and an OpenAPI drift check; keep these checks deterministic and fast. |

## Recommended remediation sequence

1. **D1.1 — Confirm ingestion behavior:** inspect and test the cron route, batch runner, configuration defaults, and Vercel schedule. Record the approved source-of-truth behavior.
2. **D1.2 — Correct contradictions:** update README, architecture, API, deployment, operations, troubleshooting, and stale code docstrings as needed. Update the deployment Referrer-Policy statement.
3. **D1.3 — Reconcile metadata:** update verification dates and exact source SHAs only for files actually reviewed and changed.
4. **D1.4 — Validate links and commands:** run link checks and execute setup/test commands from a clean checkout.
5. **D1.5 — Assign owners:** replace placeholder owners with approved roles/names and contact routes.
6. **D2 — Developer onboarding:** create a reproducible, safe local setup and seed-data workflow.
7. **D3 — API/documentation CI:** align API reference with OpenAPI and add documentation quality checks.
8. **D4/D5 — User and operations evidence:** add verified screenshots and environment-specific acceptance records after staging is available.

## Definition of done for the documentation quality pass

- All ingestion batch and schedule statements agree with implementation and tests.
- No stale response-header conflict is documented.
- Every changed document has a truthful verification date and exact source revision.
- Every critical guide has an accountable owner role and approved contact path.
- Local setup works from a clean checkout without production credentials.
- Internal relative links resolve.
- API documentation is checked against OpenAPI.
- Documentation checks run in CI.
- Live-environment claims are supported by environment-specific evidence, not repository configuration alone.


---

## Follow-up audit — 2026-12-09

> **Audit target:** `ez-v2-review` at `276782e464e10c9a78ea35607d2715c822d13334`  
> **Method:** Reviewed the documentation index, all maintained Markdown document-control headers, the governance policy and CI implementation, and compared the source baseline `851b648` with the current branch. This is a repository review, not a live-environment acceptance test.

### What changed since the original audit

The documentation remediation work is now merged in PRs #37, #38, #39, #41, #42, and #43:

- Corrected ingestion batch and schedule descriptions and related implementation docstrings.
- Expanded developer onboarding and safe database setup guidance.
- Added API/OpenAPI route-reference validation and Markdown link/anchor/document-metadata checks.
- Added role-based Foundation user workflows.
- Added release and operational readiness guidance.
- Added documentation governance, a 180-day verification-age check, and documentation-impact prompts in the PR template.

The current branch includes the governance policy at `docs/documentation-governance.md`. The CI workflow runs `dashboard/scripts/check_docs.py` and `dashboard/scripts/check_api_docs.py`.

### Freshness result

**No maintained Markdown guide was older than the 180-day verification limit on 2026-12-09.** The oldest verification dates found were 2026-11-17. The post-merge workflow on commit `276782e464e10c9a78ea35607d2715c822d13334` passed for Python 3.12, 3.13, and 3.14, including the documentation checks.

This is a date-freshness result only. It does not establish that every guide was re-read against the current implementation.

### Remaining revision-drift risk

The current freshness checker validates that an applicable-revision field exists, but it does not determine whether the referenced revision is still relevant to the document's claims. The comparison from `851b648` to the current branch reports 165 commits ahead and includes material changes to authentication/MFA, application integrity, grant import, ingestion, pipeline behavior, UI, and database migrations.

The following guides still declare older source baselines and should receive a targeted content review before their revision metadata is advanced:

| Guide | Declared baseline | Review focus |
|---|---|---|
| `docs/contributing.md` | `851b648` | Branch and PR workflow, CI commands, documentation contribution process |
| `docs/quick-start.md` | `851b648` | Current sign-in, navigation, role display, and first-user workflow |
| `docs/user-guide.md` | `851b648` | Current UI labels, permissions, pipeline and application actions |
| `docs/glossary.md` | `851b648` | Current lifecycle terminology and distinction between implementation and approved policy |
| `docs/grant-lifecycle-requirements-review.md` | `851b648` | Current implementation references and still-pending Foundation decisions |
| `docs/workflows/review-and-qualify.md` | `851b648` | Current review/qualification UI and role requirements |
| `docs/workflows/applications-and-awards.md` | `851b648` | Application, decision, award, payment, and receipt integrity behavior |
| `docs/workflows/reporting.md` | `851b648` | Current report filters, metrics, and export behavior |
| `docs/demo-acceptance.md` | `139853a` | Current acceptance criteria, evidence requirements, and demo environment assumptions |
| `docs/foundation-demo-guide.md` | `139853a` | Current UI walkthrough and honest boundaries on unverified hosted features |
| `docs/security-access-control-review.md` | Earlier review SHAs in its body | Reconcile the review evidence and control descriptions with current auth, MFA, roles, and migrations |

These baselines are evidence of what each guide says it was checked against; they are not proof by themselves that the content is wrong. Do not change the revision field or verification date until the guide has actually been checked.

### Governance automation limitation

The 180-day rule is intentionally a periodic review reminder, not a semantic documentation-drift detector. A recently dated guide can still describe an older UI or API. The checker also does not validate external links, command execution, screenshots, policy approval, or live deployment behavior.

A future improvement could require a reviewed source revision for each guide and flag when relevant implementation paths have changed since that revision. Such a check should be advisory or path-aware; a blanket “must equal current HEAD” rule would create noisy metadata churn and encourage false verification.

### Updated priority list

1. **Targeted user-workflow re-review:** quick start, user guide, glossary, review/qualification, applications/awards, reporting, and demo materials.
2. **Security evidence refresh:** reconcile the security review against current authentication, MFA, role, and migration code; retain the explicit “not a penetration test” boundary.
3. **Governance improvement:** consider path-aware revision drift detection only if it can identify relevant source changes without forcing meaningless date updates.
4. **Live acceptance remains separate:** verify staging URL, auth/MFA, Gmail, Supabase storage, cron activation, backup/restore, and screenshots only with environment-specific evidence and approved synthetic data.

### Current conclusion

The original high-priority contradictions and the missing documentation CI/governance controls have been materially addressed. The documentation set now has a useful navigation structure and automated baseline checks. The remaining quality gap is targeted re-verification of user-facing and security guides against the newer implementation, plus live-environment evidence that cannot be inferred from GitHub CI.
