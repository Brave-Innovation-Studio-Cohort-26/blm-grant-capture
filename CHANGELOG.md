# Changelog

## Unreleased

- **Run ingestion now** now runs the same jobs as the Monday schedule: it starts the Grant Finder agent and collects its finished runs, as well as processing Gmail alerts.
- Added an admin-only **Run ingestion now** button and `POST /api/ingestion-runs/run` endpoint for manual ingestion runs between scheduled runs.
- Added consolidated documentation covering architecture, setup, API access, deployment, operations, testing, users, and contribution.
- Corrected Python runtime documentation to match CI's Python 3.12.
- Added `LOG_LEVEL` to the environment example and documented required and optional variables.

## 2026-11-13

- Added ingestion retry scheduling and dead-letter handling.
- Added pipeline lifecycle reporting and stage documentation.
