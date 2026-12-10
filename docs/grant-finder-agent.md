# Grant Finder agent (scheduled)

> **Document control** — Last verified: 2026-12-10 | Applicable revision: `feat/grant-finder-agent-runs` | Audience: administrators | Owner: application maintainer.

The Grant Finder is a Claude Managed Agent ("Grant Finder for Brave Like Me") that logs in to Double the Donation, screens funders, and writes a Google Sheet. This integration runs it every week and loads its results into the dashboard as an import preview. **Nothing reaches `grants.opportunities` until a contributor reviews and confirms that preview**, exactly as with a manual upload.

## How it runs

| Job | Schedule (UTC) | What it does |
|---|---|---|
| `/api/cron/weekly` | Mondays 07:00 (2:00 AM Eastern) | Runs everything together: starts one Grant Finder agent session (skipped if a previous run is still in progress), collects any finished agent runs, then processes the Gmail alert backlog. Each step is independent, so one failing does not stop the others. Use **Run** on this job in Vercel to run everything by hand. |
| `/api/cron/grant-finder/collect` | Mondays 13:00 (8:00 AM Eastern), six hours after the agent starts | For each finished session, reads the agent's final `grant-finder-json` block, validates every record with the bulk-import rules and saves a preview. |

The individual endpoints `/api/cron/ingest` and `/api/cron/grant-finder/start` still exist for running one step alone, but are no longer scheduled.

All jobs require the `CRON_SECRET` bearer token. Each run is tracked in `grants.grant_finder_runs` with status `running`, `imported`, `no_records` or `failed` (with `last_error`).

**Scope:** each scheduled run covers Double the Donation only. GrantStation alerts already arrive by email and go through Gmail ingestion, so the kickoff message tells the agent not to log in to or crawl GrantStation. The agent may still read public funder sites to verify Double the Donation leads.

The kickoff message asks the agent to keep producing the Sheet and also to end with a `grant-finder-json` block using the same field names as the CSV importer. The agent's configuration on the Claude Platform does not need to change.

Evidence quotes are checked against what the agent actually read (its tool results). A quote that isn't found is cleared, and a "Ready for review" record is downgraded to Verify, as with uploads.

## Reviewing results

Sign in, open **Import grant opportunities**, and look under **Awaiting review**. Choose **Review** on a "Grant Finder agent" entry, check the rows, then **Confirm and save to Supabase**. Duplicates merge with existing records, and earlier human decisions are never overwritten.

## Configuration (Vercel, Production)

| Variable | Value |
|---|---|
| `GRANT_FINDER_AGENT_ID` | `agent_…` from the Claude Platform agent page |
| `GRANT_FINDER_ENVIRONMENT_ID` | `env_…` |
| `GRANT_FINDER_VAULT_ID` | `vlt_…` |
| `GRANT_FINDER_BUDGET_USD` | Optional per-run spending cap, default `10` |
| `GRANT_FINDER_MAX_RUN_HOURS` | Optional; a run still going after this is marked failed, default `24` |

The existing `ANTHROPIC_API_KEY` is used. It must belong to the same Claude Platform organization and workspace as the agent.

**Site logins never pass through this app.** Double the Donation credentials live only in the agent's vault on the Claude Platform (`DTD_USERNAME`, `DTD_PASSWORD`). The app only knows the vault ID.

## Deployment

1. Apply `dashboard/supabase/migrations/20261210_grant_finder_agent_runs.sql` in the Supabase SQL editor.
2. Add the three ID variables in Vercel, then redeploy.
3. Optional first run: Vercel → Settings → Cron Jobs → Run on `grant-finder/start`, then later on `grant-finder/collect`.

## Before scheduling

Confirm that Double the Donation's terms of service allow automated access with the organization's account.
