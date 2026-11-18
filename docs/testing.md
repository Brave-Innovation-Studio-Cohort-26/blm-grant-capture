# Testing

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (source baseline; CI result depends on workflow run) | Audience: developers and QA/CI maintainers | Owner: QA/CI owner (individual/contact to be designated).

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

The Playwright suite checks seven mobile, tablet, and desktop widths, skip navigation, table header scopes, and serious or critical axe-core violations.

## Backend tests

From the repository root:

```bash
python -m unittest discover -s dashboard/tests -p "test_*.py" -v
python -m compileall -q dashboard/app dashboard/tests
```

## PostgreSQL integration tests

Set a disposable database URL:

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/grants_test
python dashboard/tests/validate_postgres_migrations.py
python -m unittest discover -s dashboard/tests -p "test_*.py" -v
```

Do not use shared or production data for `TEST_DATABASE_URL`.

## CI

GitHub Actions uses PostgreSQL 16, Python 3.12, and Node.js 20 to validate migrations, run backend tests, compile Python, and run the frontend pipeline test.


## Windows PowerShell PostgreSQL test setup

From the repository root, set the disposable database URL for the current PowerShell session:

```powershell
$env:TEST_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/grants_test"
py dashboard/tests/validate_postgres_migrations.py
py -m unittest discover -s dashboard/tests -p "test_*.py" -v
```

Do not point this variable at a shared or production Supabase database. The migration validator creates and removes synthetic records and is intended for a disposable test database.
