# Documentation index

> **Document control** — Last verified: 2026-12-09 | Applicable revision: current source | Audience: all readers | Owner: documentation maintainer (individual/contact to be designated).

## Keeping these guides current

Every guide in `docs/` should identify its last verification date, applicable source revision, intended audience, and responsible owner. Refresh that information when code, UI labels, permissions, deployment configuration, or business policy changes. Verify technical instructions against code/tests and business requirements with an approved Foundation decision. See [Documentation governance](documentation-governance.md) for required metadata, freshness policy, and review triggers.

## Using the dashboard

- [First 10 minutes](quick-start.md) — re-verified against the repository UI and API on 2026-12-09.
- [User guide](user-guide.md) — re-verified against the repository UI, API, and authorization rules on 2026-12-09.
- [Role-based Foundation workflows](foundation-user-workflows.md) — task guidance by role, including review, qualification, applications, awards, reporting, and access support.
- [Find, review, and qualify a grant](workflows/review-and-qualify.md)
- [Track applications, decisions, and payments](workflows/applications-and-awards.md)
- [Run and export reports](workflows/reporting.md)
- [Glossary](glossary.md)
- [Troubleshooting](troubleshooting.md)

## Grant discovery and research

- [Grant Finder Prompt v1](prompts/grant-finder-v1.md) — versioned research instructions for discovering cash grants and in-kind support, screening eligibility, tracking source coverage, and preparing the four-tab Google Sheet deliverable. This is a research-agent prompt and is separate from the Gmail alert extraction prompt used by the ingestion worker.
- [Bulk grant import](bulk-grant-import.md) — supported file formats, CSV columns, preview/commit workflow, Supabase persistence, deduplication, and deployment checklist.

## Building and maintaining

- [Architecture](architecture.md)
- [Local development](local-development.md)
- [Documentation quality audit](documentation-quality-audit.md) — initial findings and follow-up audit, including remaining source-revision drift risks.
- [Documentation governance](documentation-governance.md) — metadata, freshness requirements, change-triggered review, and automated validation.
- [API guide](api.md)
- [Testing](testing.md)
- [Contributing](contributing.md)

## Demo readiness

- [Foundation/project-owner demo walkthrough](foundation-demo-guide.md)
- [Demo acceptance and recovery checklist](demo-acceptance.md)

## Operating the service

- [Deployment runbook](deployment.md)
- [Operations runbook](operations.md)
- [Release management and operational readiness](release-management.md) — release gates, role assignments, deployment verification, incident response, rollback, and release records.
- [Authentication and team roles](auth-and-roles.md)
- [Security and privacy](security-and-privacy.md)
- [Security and access-control review](security-access-control-review.md) — repository controls re-verified 2026-12-09; hosted verification limits and evidence are explicit.

## Foundation policy review

- [Grant lifecycle requirements draft](grant-lifecycle-requirements-review.md) — proposed requirements awaiting project-owner approval; not Foundation policy.

For account access, grants, application recording, and support, begin with [First 10 minutes](quick-start.md) rather than the technical references.

Start with [the root README](../README.md) for a project overview. This documentation describes the repository implementation; verify environment-specific details with the deployed service owner.
