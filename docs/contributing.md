# Contributing

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `7086886` (source baseline; no release version is declared) | Audience: repository contributors | Owner: repository maintainer (individual/contact to be designated).

## Workflow

1. Create a focused branch.
2. Make the smallest complete code or documentation change.
3. Add or update relevant tests.
4. Run the checks in [Testing](testing.md).
5. Open a pull request describing behavior, evidence, and environment requirements.

## Conventions

- Keep reusable lifecycle rules in `dashboard/app/pipeline/rules.py`.
- Keep API behavior in `dashboard/app/api/`.
- Keep frontend behavior in `dashboard/public/` and add focused tests for changed workflows.
- Apply SQL changes through a numbered migration and update migration validation.
- Never commit `.env`, credentials, refresh tokens, API keys, or private records.
- Keep README and documentation claims aligned with code and CI.

## Pull request checklist

- [ ] Unit or integration coverage added for changed behavior
- [ ] Frontend behavior test updated where relevant
- [ ] PostgreSQL migrations validated against a clean database
- [ ] Environment variable inventory updated
- [ ] API and setup documentation remain accurate
- [ ] No secrets or local database files added
- [ ] Security and role implications reviewed
