# Grant dashboard user guide

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `51035576d640e074a4eb5afbebd8db2fed75050a` (repository UI, API, and authorization rules reviewed; hosted environment and Foundation policy not independently verified) | Audience: Foundation staff, reviewers, grant writers, and workspace administrators | Owner: Foundation grant workflow owner (individual/contact to be designated).

This guide explains the current dashboard workflows for Foundation staff. It is based on the repository UI and API behavior, not a promise that every hosted deployment has the same data or configuration.

Start with [First 10 minutes](quick-start.md) if this is your first visit.

## Sign in and access

The dashboard uses organization Supabase Auth accounts. When the Opportunities list reports that sign-in is required, use the email/password form rendered in the Opportunities section. A successful sign-in establishes an HTTP-only session using server-managed cookies.

If you cannot sign in, retry once and then contact your workspace administrator. An administrator must provision the account and assign a role. Never share passwords or session links.

The Grant pipeline displays your effective role. Users without an explicit role assignment are treated as Viewers. Administrator role-management endpoints require an Admin role and an AAL2 session; the dashboard provides authenticator enrollment and verification controls when needed. See [Authentication and team roles](auth-and-roles.md).

## Dashboard sections

| Section | What it is for |
| --- | --- |
| Overview | Ingestion activity, bulk grant import, Foundation organization profile, program descriptions, and grant-fit reference criteria |
| Grant pipeline | Nine-stage lifecycle, open-pipeline totals, active awards, tasks, upcoming deadlines, Stage guide, and Program/Cycle filters |
| Opportunities | Search by title/funder, status and stage filters, paginated results, and grant-profile access |
| Grant profile | Opportunity facts, requirements, source-document filenames, annual applications, application decisions, payments, status history, and pipeline actions |
| Applications | Application cycles with draft status, outcome, awarded amount, and received amount; select a row to reopen its grant profile |
| Reporting | Portfolio totals and breakdowns, with application-year/date filters and CSV export |

The sidebar moves above the workspace at widths of 860 pixels and below. It is not replaced by a compact navigation menu.

## Finding and reviewing an opportunity

1. Go to **Opportunities**.
2. Search by grant title or funder. Search is applied as you type.
3. Optionally select a **Pipeline stage** or **Status** filter. Use **Previous** and **Next** to browse pages. Program and Cycle filters are available in **Grant pipeline**, not the Opportunities list.
4. Select **View details** to open the grant profile. Review the title, funder, status, deadline, award amount, requirements, and listed source-document filenames.
5. Check extracted facts against the original email or notice. The profile lists filenames; it does not provide a file preview or download action.
6. If program, cycle, or notes need correction, use **Edit details** in the pipeline actions. Other opportunity fields are not editable through that control. Ask an administrator or the grant workflow owner how to correct title, funder, deadline, or amount. Do not silently advance a record with unverified information.

For a complete walkthrough, see [Find, review, and qualify a grant](workflows/review-and-qualify.md).

## Overview and bulk grant import

The Overview includes ingestion activity, the Foundation organization profile, program descriptions, and a grant-fit reference panel. The reference panel describes criteria to consider; **the live opportunity list does not calculate or rank a grant-fit score**.

Contributors, Grant Writers, and Admins can use **Import grant opportunities**:

1. Select a CSV, XLSX, PDF, DOCX, or TXT file (maximum 10 MB). CSV/XLSX input should include a title or opportunity column.
2. Choose **Upload and preview**. The preview reports accepted records, rejected rows, warnings, and dispositions such as new or matched records.
3. Review the preview carefully. No opportunity rows are committed by the preview action.
4. Select **Confirm and save to Supabase** to commit the reviewed batch. The result reports how many new opportunities were created and how many existing opportunities were matched.

Do not treat a successful file upload as proof that every row was imported. Review rejected rows and warnings, then verify the resulting opportunities in the list. See [Bulk grant import](bulk-grant-import.md) for the full import contract and known limitations.

## Grant lifecycle and decisions

> **Policy boundary:** Stage names and current application behavior are documented here. Detailed Grant Setup, Grant Activation, and Stewardship exit requirements remain subject to Foundation approval.

Open **Grant pipeline** to see the nine-stage lifecycle. Use its **Program** and **Cycle** filters to narrow the pipeline summary. Select a stage to open the Opportunities list filtered to that stage. Use **Stage guide** for the in-product explanations.

The lifecycle is not an automatic approval score. People evaluate fit and verify details. A grant writer must confirm fit before moving from New Suspects to Prospects and provide verified timeline/cycle, amount, application deadline, and decision process before moving from Prospects to Qualified.

Grants move forward one stage at a time. At Award Notification, a grant writer records **Won** or **Lost**. Lost grants remain at that stage for the record; only won grants can advance to Grant Setup. There is no separate “do not pursue” action before Award Notification in the current UI. If the organization decides not to pursue an earlier opportunity, ask the workflow owner for the approved recording process rather than marking it lost.

The detailed [review and qualification walkthrough](workflows/review-and-qualify.md) covers each action.

## Applications, awards, and payments

Applications are annual records attached to an opportunity:

- Start an application from the grant profile by entering its cycle year and optional requested amount.
- Contributors and higher roles can create applications and update preparation status.
- Available preparation statuses are Not started, Drafting, Internal review, Ready to submit, Submitted, Blocked, and Withdrawn.
- Set **Submitted** only after the application has actually been sent to the funder. The dashboard records a submission date when that status is saved; it does not submit the application or verify a funder receipt.
- A Grant Writer or Admin records an approved/awarded or denied decision after submission. Approved requires an award amount; denied must not have one. A recorded decision cannot be overwritten through the normal workflow.
- Record payments only for an approved application with an award. Each payment date cannot be in the future, and cumulative payments cannot exceed the recorded award.

See [Track applications, decisions, and payments](workflows/applications-and-awards.md).

## Tasks and deadlines

The Grant pipeline's **Your next steps** panel shows up to five open tasks by due date, with a **View all** action for the full open-task list. Contributors and higher roles can add, edit, complete, and delete tasks. Tasks can optionally be linked to a grant. Upcoming grant deadlines appear separately in **On the horizon**.

## Reports and exports

Portfolio reporting summarizes application counts, submissions, decisions, requested amounts, awards, receipts, and outstanding balances. Optional application-year, start-date, and end-date filters narrow the report. Select **Run report** to apply the filters. **Export CSV** downloads the portfolio report for the selected filters. The Grant pipeline's **Export** is a separate export of opportunity/pipeline data.

See [Run and export reports](workflows/reporting.md).

## Roles

Roles are ordered from least to most privileged. The API enforces access even when the interface hides or disables controls.

| Role | Current capabilities |
| --- | --- |
| Viewer | Read opportunities, pipeline, applications, and reports; export |
| Contributor | Viewer capabilities plus bulk grant import, add/edit opportunities, move grants after qualification, manage tasks, and create/update applications |
| Grant Writer | Contributor capabilities plus confirm fit, qualify opportunities, record grant award outcomes, record application decisions, and record payments |
| Admin | Grant Writer capabilities plus user-role administration, legacy backup import, and retry failed/dead-letter ingestion runs |

Role administration requires an Admin role and a current AAL2 (verified MFA) session. The Admin role does not bypass application-level safeguards such as the last-Admin protection. Contact an administrator to request access or a role change. The repository does not show a staff-facing role-management screen.

## Errors and updates

- **401 Unauthorized / sign-in required**: sign in again, then reload. If the issue persists, contact the administrator.
- **403 Forbidden**: your current role cannot perform the action. Contact an administrator; do not ask another user to share credentials.
- **409 Conflict**: the record may have changed, a duplicate application exists for the cycle, or the action is no longer valid. Reload the record and review its current state before retrying.
- **422 Validation**: a required value is missing or invalid. Read the message and correct only facts verified from the original source.
- **503 Service unavailable**: an authentication or database integration may not be configured or reachable. Contact the administrator rather than repeatedly retrying a write.

For more cases, see [Troubleshooting](troubleshooting.md).
