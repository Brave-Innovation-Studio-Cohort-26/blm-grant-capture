# Documentation governance

> **Document control** — Last verified: 2026-12-09 | Applicable revision: current source | Audience: contributors and maintainers | Owner: documentation maintainer (individual/contact to be designated).

## Purpose

Keep the documentation trustworthy as application behavior, APIs, permissions, configuration, and operating procedures change. These checks are automated guardrails, not a substitute for technical review or Foundation policy approval.

## Required document control

Every maintained Markdown guide under `docs/` must state:

- **Last verified** — ISO date (`YYYY-MM-DD`) when the instructions were checked against the current implementation or approved policy.
- **Applicable revision** — the source revision or an explicit statement such as `current source`.
- **Audience** — who should use the guide.
- **Owner** — the responsible role or named maintainer. Do not invent a person; use a role and mark the contact as to be designated until assigned.

The documentation CI check rejects missing or malformed metadata, dates in the future, and guides not verified within the preceding 180 days. Update the date only after actually reviewing the guide; do not bulk-refresh dates to silence CI. The historical documentation audit is exempt because it records findings at a point in time.

## Change-triggered review

When a change affects any of the following, review the corresponding docs in the same pull request or explain why no documentation change is needed:

| Change area | Documentation to review |
| --- | --- |
| API routes, request/response behavior, validation | `docs/api.md` and relevant workflow guides |
| UI labels, user tasks, lifecycle transitions | `docs/user-guide.md`, role workflows, and affected walkthroughs |
| Authentication, roles, permissions, audit history | `docs/auth-and-roles.md`, `docs/security-and-privacy.md` |
| Environment variables, integrations, database migrations | `docs/local-development.md`, `docs/deployment.md`, `docs/testing.md` |
| Scheduling, ingestion capacity, retries, incidents, recovery | `README.md`, `docs/operations.md`, `docs/release-management.md` |
| Foundation policy or approval gates | Requirements remain explicitly marked as draft until an authorized project owner approves them |

The pull request template asks contributors to record documentation impact and metadata currency.

## Automated checks

The test workflow runs `dashboard/scripts/check_docs.py` to validate relative Markdown links, heading anchors, required metadata, and verification age. It also runs `dashboard/scripts/check_api_docs.py` to compare documented API method/path references with the generated FastAPI OpenAPI schema.

These checks do not validate external URLs, screenshot accuracy, prose quality, accessibility of the rendered docs, or whether a business policy has been approved. Review those manually. API route existence is not a full OpenAPI contract or example-validation test.

## Review cadence

- Re-verify operational, security, and deployment guidance whenever the relevant implementation or hosting configuration changes.
- Re-verify all maintained guides at least every 180 days.
- Review the documentation index when adding, renaming, or removing a guide.
- Keep screenshots out of the docs until an authenticated non-production environment and approved synthetic data are available.
