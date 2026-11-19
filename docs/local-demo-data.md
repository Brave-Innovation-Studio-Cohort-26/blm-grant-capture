# Local synthetic demo data

This helper creates fictional opportunity, application, award, and receipt records for local development. It does not create Gmail messages, Auth users, OAuth credentials, storage objects, or audit events.

## Safety boundary

- Use a disposable PostgreSQL database on the same machine only.
- Set `LOCAL_DEMO_DATABASE_URL`; the helper rejects every hostname except `localhost`, `127.0.0.1`, and `::1`.
- Hosted Supabase URLs are rejected before a database connection is opened.
- Apply `dashboard/supabase/schema.sql` and every numbered migration to the disposable database first.
- Every opportunity uses source `LOCAL DEMO — SYNTHETIC` and a `DEMO —` title.
- Reset deletes only opportunities carrying that exact source marker. Foreign-key cascades remove their dependent applications, receipts, tasks, requirements, and documents; unrelated records are not truncated.
- Do not use a shared development database, staging database, or production database.

## Run it

From the `dashboard` directory, with the project's Python dependencies installed:

PowerShell:

```powershell
$env:LOCAL_DEMO_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/grants_demo"
python -m app.demo_data --seed
```

Bash:

```bash
export LOCAL_DEMO_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/grants_demo"
python -m app.demo_data --seed
```

Seeding is repeatable. It creates five opportunities spanning New Suspects, Qualified, application in progress, lost, and awarded states; two cycle-specific applications; and one partial award receipt.

To remove only the synthetic dataset:

```powershell
python -m app.demo_data --reset --confirm-local-demo-reset
```

The reset flag is intentionally explicit. It refuses to run without the confirmation argument and still checks that the database hostname is loopback.

## Verify

Run the safety and fixture contract tests from the `dashboard` directory (the same working directory used by CI):

```bash
python -m unittest tests.test_local_demo_data -v
```

Then open the local dashboard and verify the pipeline and applications views. These records are fictional UI/test fixtures, not approved Foundation demo data and not evidence of live ingestion or hosted staging readiness. Replace or remove them before any real-data walkthrough.
