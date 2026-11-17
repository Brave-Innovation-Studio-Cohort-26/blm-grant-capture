# Grant dashboard user guide

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `7086886` (source baseline; business policy pending approval where noted) | Audience: Foundation staff, reviewers, and grant writers | Owner: Foundation grant workflow owner (individual/contact to be designated).

This guide explains the current dashboard workflows for Foundation staff. It is based on the repository UI, not a promise that every hosted deployment has the same data or configuration.

Start with [First 10 minutes](quick-start.md) if this is your first visit.

## Sign in and access

The dashboard uses organization Supabase Auth accounts. When the dashboard reports that sign-in is required, use the email/password form in the Opportunities section. A successful sign-in stores an HTTP-only session cookie.

If you cannot sign in, retry once and then contact your workspace administrator. An administrator must provision the account and assign a role. Never share passwords or session links.

## Dashboard sections

| Section | What it is for |
| --- | --- |
| Overview | Foundation profile, ingestion activity, opportunities, applications, and reports |
| Grant pipeline | Nine-stage grant lifecycle, counts and amounts, program/cycle filters, tasks, and upcoming deadlines |
| Opportunities | Search, status/stage filters, paginated results, and detail access |
| Grant profile | Opportunity facts, requirements, source-document filenames, annual applications, and pipeline actions |
| Applications | Applications grouped by grant and year; select a row to open the grant profile |
| Portfolio reporting | Application totals and breakdowns, with optional cycle and date filters and CSV export |

The sidebar becomes a normal page section on narrow screens. Scroll past it to reach dashboard content.

## Finding and reviewing an opportunity

1. Go to **Opportunities**.
2. Search by grant title or funder. Search is applied as you type.
3. Optionally select a **Pipeline stage** or **Status** filter. Use **Previous** and **Next** to browse pages.
4. Select **View details**. Review the title, funder, status, deadline, award amount, requirements, and listed source-document filenames.
5. Check extracted facts against the original email or notice. The detail panel lists filenames; it does not provide a file preview or download action.
6. If a value is wrong, use the pipeline's **Edit details** action to update the fields currently exposed there: program, cycle, and notes. Other fields are not editable in this UI. Ask an administrator or the grant workflow owner how to correct title, funder, deadline, or amount. Do not silently advance a record with unverified information.

For a complete walkthrough, see [Find, review, and qualify a grant](workflows/review-and-qualify.md).

## Grant lifecycle and decisions

> **Policy boundary:** Stage names and current application behavior are documented here. Detailed Grant Setup, Grant Activation and Stewardship exit requirements remain subject to Foundation approval.

Open **Grant pipeline** to see the hourglass lifecycle. Use its **Program** and **Cycle** filters to narrow the pipeline summary. Select a stage to open the Opportunities list filtered to that stage. Use **Stage guide** for the in-product explanations.

The lifecycle is not an automatic approval score. People evaluate fit and verify details. A grant writer must confirm fit before moving from New Suspects to Prospects and provide verified timeline/cycle, amount, application deadline, and decision process before moving from Prospects to Qualified.

Grants move forward one stage at a time. At Award Notification, a grant writer records **Won** or **Lost**. Lost grants remain at that stage for the record; only won grants can advance to Grant Setup. There is no separate “do not pursue” action before Award Notification in the current UI. If the organization decides not to pursue an earlier opportunity, ask the workflow owner for the approved recording process rather than marking it lost.

The detailed [review and qualification walkthrough](workflows/review-and-qualify.md) covers each action.

## Applications, awards, and payments

Applications are annual records attached to an opportunity:

- Start an application from the grant profile by entering its cycle year and requested amount.
- Contributors and higher roles can update the preparation status.
- Set **Submitted** only after the application has actually been sent to the funder. The dashboard records a submission date when that status is saved; it does not submit the application or verify a funder receipt.
- A grant writer or admin records an approved/awarded or denied decision after submission. Approved requires an award amount; denied must not have one.
- Record payments only for an approved application with an award. Each payment date cannot be in the future, and the cumulative payments cannot exceed the recorded award.

See [Track applications, decisions, and payments](workflows/applications-and-awards.md).

## Tasks and deadlines

The Grant pipeline's **Your next steps** panel shows open tasks by due date. Contributors and higher roles can add tasks, mark tasks complete, and manage task entries. A task may be linked to a grant. Upcoming deadlines are shown separately in **On the horizon**.

## Reports and exports

Portfolio reporting summarizes application counts, submissions, decisions, requested amounts, awards, receipts, and outstanding balances. Optional cycle, start-date, and end-date filters narrow the report. **Export CSV** downloads the currently filtered report. Pipeline **Export** is a separate export of grant pipeline data.

See [Run and export reports](workflows/reporting.md).

## Roles

Roles are ordered from least to most privileged. The API enforces access even when the interface hides or disables controls.

| Role | Current capabilities |
| --- | --- |
| Viewer | Read opportunities, pipeline, applications, and reports; export |
| Contributor | Viewer capabilities plus add/edit opportunities, move grants after qualification, manage tasks, and create/update applications |
| Grant writer | Contributor capabilities plus confirm fit, qualify opportunities, record grant award outcomes, record application decisions, and record payments |
| Admin | Grant-writer capabilities plus user-role administration and retry failed/dead-letter ingestion runs |

Contact an administrator to request access or a role change. The repository does not show a staff-facing role-management screen.

## Errors and updates

- **403 Forbidden**: your current role cannot perform the action. Contact an administrator; do not ask another user to share credentials.
- **409 Conflict**: the record may have changed, a duplicate application exists for the cycle, or the action is no longer valid. Reload the record and review its current state before retrying.
- **422 Validation**: a required value is missing or invalid. Read the message and correct only facts verified from the original source.
- **Sign-in/session message**: sign in again, then reload.

For more cases, see [Troubleshooting](troubleshooting.md).
