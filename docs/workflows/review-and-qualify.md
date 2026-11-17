# Workflow: find, review, and qualify a grant

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (source baseline; business policy pending approval where noted) | Audience: contributors and grant writers | Owner: Foundation grant workflow owner (individual/contact to be designated).

## Before you start

- Sign in with your organization account.
- Have the original grant email or notice available.
- A grant writer is required to confirm fit and qualify an opportunity.

## Find the record

1. Open **Opportunities**.
2. Search by title or funder.
3. Filter by pipeline stage or status as needed. Program and cycle filters are available on **Grant pipeline**, not the Opportunities list.
4. Select **View details** to open the grant profile.

## Verify the source

Compare the displayed title, funder, deadline, award amount, and requirements with the actual grant notice. The profile shows source-document filenames but does not open or download the files. If you cannot access the original source, pause and ask the workspace administrator or grant owner.

If values differ, do not advance the opportunity with unverified information. **Edit details** currently exposes program, cycle, and notes. For other corrections, contact the administrator/workflow owner.

## Confirm fit: New Suspects → Prospects

1. Open **Grant pipeline** and select **New Suspects**, or open the profile and select **Open pipeline actions**.
2. Confirm organizational fit against eligibility, service area, program, restrictions, and funder requirements.
3. A grant writer checks **I evaluated this opportunity and confirm it is a fit**.
4. Select **Move to Prospects**.
5. Reopen or refresh the grant and confirm the stage is now Prospects.

If fit is not confirmed, leave the opportunity in New Suspects and discuss it with the grant lead. The current UI has no distinct “do not pursue” action before Award Notification.

## Qualify: Prospects → Qualified

A grant writer compares and verifies all of the following against the notice:

1. **Timeline or cycle**
2. **Grant amount**
3. **Application due date**
4. **Decision process**
5. Check **I verified these details**
6. Select **Move to Qualified**

The API rejects qualification if a required detail is missing or confirmation is not checked. If the information cannot be verified, do not guess; leave it in Prospects and request clarification.

## Later stages and award decision

- Contributors and higher roles move grants from Qualified through LOI/Application, Final Presentation, Award Notification, and then post-award stages one step at a time.
- At Award Notification, a grant writer records **Won** or **Lost**.
- A lost grant stays at Award Notification. A won grant can move to Grant Setup, Grant Activation, and Stewardship & Reporting.
- Review the event/history display after a change. If the grant changed concurrently, reload and verify its current stage before trying again.

> **Policy boundary:** Stage names and current application behavior are documented here. Detailed Grant Setup, Grant Activation and Stewardship exit requirements remain subject to Foundation approval.

## If the action is blocked

Use [Troubleshooting](../troubleshooting.md) for role, validation, and conflict errors. An expired deadline does not prove that a funder will reject a late application; verify with the funder and follow organizational policy.
