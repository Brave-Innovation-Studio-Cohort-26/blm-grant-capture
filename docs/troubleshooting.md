# Troubleshooting

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `ez-v2-review` (repository source branch; support contacts not configured in repository) | Audience: Foundation dashboard users and administrators | Owner: workspace support/service owner (individual/contact to be designated).

If an issue persists, contact the workspace administrator or the designated grant workflow owner. Include the dashboard section, grant title or application cycle, approximate time, and exact displayed error. Do not send passwords, session cookies, API keys, or sensitive source documents through an unapproved channel.

## Who to contact

| Problem area | Owner |
| --- | --- |
| Sign-in, account, or role assignment | Workspace administrator |
| Grant details, fit, eligibility, or a workflow decision | Foundation grant workflow owner |
| Application preparation, award record, or payment entry | Grant workflow owner; finance contact for financial-record discrepancies |
| Gmail ingestion, LLM extraction, or stored attachments | Service operations owner |
| Dashboard outage, deployment, or response-header warning | Deployment/service owner |
| Suspected credential or data exposure | Organization security/incident contact immediately |

This repository does not contain individual names or approved contact channels. Ask the organization to publish them before staff rely on this guide for escalation.

| What you see | What to check | Next step |
| --- | --- | --- |
| Sign-in required or session expired | Confirm you are using the organization account and correct dashboard URL | Sign in again. If it fails, ask an administrator to confirm account access and Supabase Auth status |
| Opportunity list is empty | Clear search and status/stage filters; verify you are signed in | If still empty, the connected environment may not have records or the API may be unavailable; contact the administrator |
| “No live opportunities match these filters” | The current search/filter combination returned no records | Clear filters or broaden the search |
| 403 / action unavailable | The role may be read-only or below the action's minimum role | Ask an administrator to confirm the assigned role; do not use another person's account |
| 409 conflict | Duplicate application cycle, stale record version, or a decision/state conflict | Reload the grant profile and inspect the current record before retrying |
| 422 validation message | A required field, date, amount, or confirmation is missing/invalid | Verify the value against the source notice and correct it; do not guess |
| Grant profile does not load | Check sign-in and retry once | If other sections work, share the error and grant title with the administrator |
| Source document filename is listed but the file is unavailable | The dashboard currently displays the filename only | Ask the administrator or grant owner for the approved access path to the stored email/attachment |
| Application not visible | Check its cycle and whether it was created on the correct grant profile | Open the grant profile and review Applications by year; contact the workflow owner if it is still missing |
| Payment cannot be recorded | Application must be approved and have an award; payment date cannot be future; total receipts cannot exceed award | Verify the decision, award amount, date, and previously recorded receipts |
| Ingestion run failed or is dead-letter | Admin-only operational state; inspect last error and attempts | Ask an admin to inspect the source message and storage state before retrying |
| New Gmail messages are not appearing quickly | Current repository Vercel config schedules one invocation daily at 07:00 UTC. Each invocation processes a bounded batch (default up to 5 eligible messages, subject to the 240-second time budget) | The default configured ceiling is up to 5 eligible messages per day, so a larger incoming volume can create a backlog. Contact the service owner to review backlog size, run failures, and hosting schedule activation. |
| Report shows no records or export fails | Check cycle and date filters, sign-in, and whether application records exist | Clear filters, run the report again, then contact the administrator if it still fails |

## Safe escalation

Provide:

- dashboard URL/environment name (not a secret)
- section and action being used
- grant title or application year (avoid sharing unnecessary personal or confidential details)
- exact error text and time
- what you already tried

Do not manually change database records or repeatedly retry ingestion without an administrator.
