# Changelog

## Unreleased

- Grant Finder results that list requirements or source conflicts as plain text are now imported for review instead of rejected.
- Grants and applications now get their application link automatically from a daily web search and from confirmed Grant Finder imports.
- Fixed application workspace saves (portal link, documents, budget, narrative, review, submission, correspondence, obligations), which the audit log was rejecting.
- Production builds now apply new database migrations before the new version goes live, and fail without changing anything if a migration fails.
- **Run ingestion now** now runs the same jobs as the Monday schedule: it starts the Grant Finder agent and collects its finished runs, as well as processing Gmail alerts.
- Added an admin-only **Run ingestion now** button and `POST /api/ingestion-runs/run` endpoint for manual ingestion runs between scheduled runs.
- Added consolidated documentation covering architecture, setup, API access, deployment, operations, testing, users, and contribution.
- Corrected Python runtime documentation to match CI's Python 3.12.
- Added `LOG_LEVEL` to the environment example and documented required and optional variables.

## 2026-11-13

- Added ingestion retry scheduling and dead-letter handling.
- Added pipeline lifecycle reporting and stage documentation.
