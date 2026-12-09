# Testing

> **Document control** — Last verified: 2026-11-30 | Applicable revision: current source (CI result depends on workflow run) | Audience: developers and QA/CI maintainers | Owner: QA/CI owner (individual/contact to be designated).

## Frontend behavior

From `dashboard`:

```bash
node tests/pipeline_view_test.js
```

This verifies pipeline copy, lifecycle stages, financial values, filters, role behavior, signed-out behavior, and stage navigation.

## Responsive and accessibility tests

From `dashboard`:

```bash
npm ci
npx playwright install chromium
npm run test:ui
```

The Playwright suite checks seven mobile, tablet, and desktop widths, skip navigation, table header scopes, serious or critical axe-core violations, and the TOTP enrollment/step-up flow.

## Backend tests

From the repository root:

```bash
python -m unittest discover -s dashboard/tests -p "test_*.py" -v
python -m compileall -q dashboard/app dashboard/tests
```

## PostgreSQL integration tests

Set a disposable database URL. The migration validator also checks role-table grants/RLS and the serialized last-Admin guard:

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/grants_test
python dashboard/tests/validate_postgres_migrations.py
python -m unittest discover -s dashboard/tests -p "test_*.py" -v
```

Do not use shared or production data for `TEST_DATABASE_URL`.

## Documentation quality checks

From the repository root:

```bash
python dashboard/scripts/check_docs.py
python dashboard/scripts/check_api_docs.py
```

The Markdown check validates relative links (including Markdown heading anchors) in the root README and `docs/**/*.md`, and checks the required document-control fields on each guide. The documentation audit report is exempt from document-control metadata because it is an audit artifact rather than a maintained guide.

The API check imports the FastAPI app, generates its OpenAPI schema, and verifies that every documented method/path reference in `docs/api.md` still maps to a route. It checks route existence and path-parameter shape; it does not prove request/response examples, permission descriptions, or narrative behavior are correct. Those still require review against OpenAPI, implementation, and tests.

## CI

GitHub Actions is configured to test Python 3.12, 3.13, and 3.14 against PostgreSQL 16, alongside Node.js 20 checks. Python 3.12 is the established baseline; compatibility on 3.13 and 3.14 remains provisional until their matrix jobs pass. Each matrix job validates migrations, runs backend tests, compiles Python, and runs frontend checks.


## Windows PowerShell PostgreSQL test setup

From the repository root, set the disposable database URL for the current PowerShell session:

```powershell
$env:TEST_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/grants_test"
py dashboard/tests/validate_postgres_migrations.py
py -m unittest discover -s dashboard/tests -p "test_*.py" -v
```

Do not point this variable at a shared or production Supabase database. The migration validator creates and removes synthetic records and is intended for a disposable test database.
