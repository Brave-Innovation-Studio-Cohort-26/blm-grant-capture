# Workflow: find, review, and qualify a grant

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `5677272f336437547401b9a40ad292659c432b27` (repository UI, pipeline rules, and API reviewed; hosted environment and Foundation policy not independently verified) | Audience: Contributors and Grant Writers | Owner: Foundation grant workflow owner (individual/contact to be designated).

## Before you start

- Sign in with your organization account.
- Have the original grant email or notice available. The profile lists source-document filenames, not a file preview or download.
- A Grant Writer or Admin is required to confirm fit, qualify an opportunity, and record an award outcome.
- Verify facts against the funder's current notice and the Foundation's approved eligibility criteria. The dashboard does not calculate a grant-fit score.

## Find the opportunity

1. Open **Opportunities**.
2. Search by grant title or funder.
3. Filter by **Pipeline stage** or **Status** as needed. Use **Previous** and **Next** to browse pages.
4. For Program and Cycle filters, open **Grant pipeline**.
5. Select **View details** to open the grant profile.

## Verify the source

Compare the displayed title, funder, deadline, potential award, requirements, and source-document filenames with the actual grant notice. If you cannot access the original source, pause and ask the workspace administrator or grant owner.

**Edit details** currently exposes Program, Cycle, and Notes. It is not a general-purpose editor for title, funder, deadline, award amount, or requirements. For those corrections, contact the administrator or workflow owner. Do not advance an opportunity with unverified information.

## Confirm fit: New Suspects → Prospects

1. Open **Grant pipeline** and select **New Suspects**, or open the grant profile and select **Open pipeline actions**.
2. Review eligibility, service area, program alignment, restrictions, and funder requirements against the source notice and approved Foundation criteria.
3. A Grant Writer or Admin checks **I evaluated this opportunity and confirm it is a fit**.
4. Select **Move to Prospects**.
5. Refresh the profile or pipeline and confirm the stage changed.

If fit is not confirmed, leave the opportunity in New Suspects and discuss it with the grant lead. There is no distinct “do not pursue” action before Award Notification in the current workflow.

## Qualify: Prospects → Qualified

A Grant Writer or Admin must verify all of the following against the notice:

1. **Timeline or cycle**
2. **Grant amount**
3. **Application due date**
4. **Decision process**
5. Check **I verified these details**
6. Select **Move to Qualified**

The API rejects the transition if a required value is missing or the confirmation is not checked. If information cannot be verified, do not guess; leave the opportunity in Prospects and request clarification.

## Move through later stages

- A Contributor, Grant Writer, or Admin can move a grant forward one stage at a time after it is Qualified.
- The remaining stages are **LOI and/or Application**, **Final Presentation**, and **Award Notification — Close Win/Loss**.
- At Award Notification, a Grant Writer or Admin records **Won** or **Lost**.
- A Lost grant cannot move forward. A Won grant can advance to **Grant Setup**, **Grant Activation**, and **Stewardship & Reporting**.
- **Stewardship & Reporting** is the final stage.

After a change, review the stage and history display. If another user changed the grant concurrently or an action returns a conflict, reload the profile and verify its current state before retrying.

> **Policy boundary:** The stage names and implemented transition gates are documented here. Detailed Grant Setup, Grant Activation, and Stewardship exit requirements remain subject to Foundation approval. Do not treat this guide as approval of those policies.

## If an action is blocked

- **403 Forbidden:** your role does not permit this action. Ask an administrator for the appropriate role.
- **422 Validation / gate not met:** review the missing or unverified fields and correct them using the source notice.
- **409 Conflict:** reload the opportunity; its state may have changed or the requested transition may no longer be valid.
- **503 Service unavailable:** contact the workspace administrator; do not repeatedly submit the same write.

An expired deadline does not prove that a funder will reject a late application. Verify with the funder and follow organizational policy.
