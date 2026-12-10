# Deployment overview

The Coolify staging deployment is defined in `compose.staging.yaml`. Follow [deployment/COOLIFY.md](deployment/COOLIFY.md) for staging setup, scheduled ingestion, acceptance checks, and production cutover.

Current runtime:
- FastAPI serves API routes and the static dashboard from `dashboard/app/main.py`.
- Python ingestion is a bounded one-shot job started with `python -m app.run_worker`.
- Supabase Cloud provides PostgreSQL, Auth, and Storage.
- Vercel configuration remains in `dashboard/vercel.json` until production cutover is complete.

No production deployment or infrastructure provisioning is performed by these files alone.
