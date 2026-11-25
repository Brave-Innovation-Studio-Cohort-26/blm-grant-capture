# Documentation index

> **Document control** — Last verified: 2026-11-18 | Applicable revision: `139853a` (source baseline; no release version is declared) | Audience: all readers | Owner: documentation maintainer (individual/contact to be designated).

## Keeping these guides current

Every guide in `docs/` must begin with a document-control line containing:

- **Last verified** date.
- **Applicable version/revision** checked against. Use the product release if one exists; otherwise identify the source commit and say that no release version is declared.
- **Intended audience**.
- **Owner** responsible for reviewing changes. Record the accountable role and named person or approved contact channel when assigned.

The source baseline checked for this documentation update is `139853a8b737d4b5197116bae558d1742aca8fc8` on `ez-v2-review`; it is not a product release number. The date/revision above applies to this index review, not automatically to every linked guide. Each guide's own document-control line remains its last recorded verification and should be refreshed when that guide is rechecked. Owner roles below are proposed responsibility assignments, not named organizational contacts. The organization must designate people and support channels before using escalation guidance as an operational contact list.

When code, UI labels, permissions, deployment configuration, or business policy changes, update the affected guide and its verification metadata in the same change. Verify technical instructions against code/tests; verify business requirements with an approved Foundation decision. Keep screenshots limited to current staging views with synthetic or properly redacted data, and label their capture date and applicable UI version. Do not present visual references from other products as screenshots of this dashboard.

## Using the dashboard

- [First 10 minutes](quick-start.md)
- [User guide](user-guide.md)
- [Find, review, and qualify a grant](workflows/review-and-qualify.md)
- [Track applications, decisions, and payments](workflows/applications-and-awards.md)
- [Run and export reports](workflows/reporting.md)
- [Glossary](glossary.md)
- [Troubleshooting](troubleshooting.md)

## Building and maintaining

- [Architecture](architecture.md)
- [Local development](local-development.md)
- [API guide](api.md)
- [Testing](testing.md)
- [Contributing](contributing.md)

## Demo readiness

- [Foundation/project-owner demo walkthrough](foundation-demo-guide.md) — 12-minute value-focused presentation, navigation sequence, talk track, and fallback guidance.
- [Demo acceptance and recovery checklist](demo-acceptance.md) — readiness gates and evidence checklist; unchecked items remain open until verified.

## Operating the service

- [Deployment runbook](deployment.md)
- [Operations runbook](operations.md)
- [Security and privacy](security-and-privacy.md)
- [Security and access-control review](security-access-control-review.md)

## Foundation policy review

- [Grant lifecycle requirements draft](grant-lifecycle-requirements-review.md) — proposed requirements awaiting project-owner approval; not Foundation policy.

For account access, grants, application recording, and support, begin with [First 10 minutes](quick-start.md) rather than the technical references.

Start with [the root README](../README.md) for a project overview. This documentation describes the repository implementation; verify environment-specific details with the deployed service owner.
