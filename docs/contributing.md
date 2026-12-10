# Contributing

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (source baseline; no release version is declared) | Audience: repository contributors | Owner: repository maintainer (individual/contact to be designated).

## Source branches

- `ez-v2-review` is the canonical implementation branch.
- `dev-review` is the staging branch.
- Feature branches should start from the latest `ez-v2-review` commit and PR back into it.
- Do not make direct commits to shared branches. Keep production deployment separate from merging to staging.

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
- Run `python dashboard/scripts/check_docs.py` and `python dashboard/scripts/check_api_docs.py` when changing documentation or API routes.
- Update `docs/api.md` when adding, removing, or changing an API route; use the generated `/openapi.json` schema as the contract reference.
- Keep examples illustrative and verify payloads, status codes, authorization, and side effects against route code/tests before documenting them.

## Pull request checklist

- [ ] Unit or integration coverage added for changed behavior
- [ ] Frontend behavior test updated where relevant
- [ ] PostgreSQL migrations validated against a clean disposable database
- [ ] Staging behavior verified against the exact PR/merge commit SHA when the change affects runtime behavior
- [ ] Environment variable inventory updated
- [ ] API and setup documentation remain accurate
- [ ] No secrets or local database files added
- [ ] Security and role implications reviewed
