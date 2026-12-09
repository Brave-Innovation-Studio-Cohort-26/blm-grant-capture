# Foundation staff: role-based workflow guide

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `8644847` (documentation baseline; verify the deployed environment separately) | Audience: Foundation staff, reviewers, grant writers, and workspace administrators | Owner: Foundation workflow owner (named individual/contact to be designated).

This guide is a practical task map for staff using the grant dashboard. It describes the current repository UI and authorization behavior. It does not replace funder instructions, Foundation approval policy, or administrator guidance. Hosted availability and configuration must be confirmed for the environment you use.

## Start with the right role

| If your work is… | Minimum role to request | Typical actions |
| --- | --- | --- |
| Reviewing records and reports | Viewer | Search opportunities, inspect details, view pipeline and reports, export |
| Maintaining routine records and tasks | Contributor | Create/update opportunities, move grants after qualification, manage tasks, create/update applications |
| Confirming fit and grant outcomes | Grant Writer | Confirm fit, qualify opportunities, record award outcomes, application decisions, and payments |
| Managing access and failed ingestion | Admin | All grant-writer actions, role administration, retry failed/dead-letter ingestion |

Roles are enforced by the API. A missing or disabled control may reflect permissions; do not use another person's account. Ask the workspace administrator to verify your assigned role. See [Authentication and team roles](auth-and-roles.md) for provisioning and administrator MFA.

## Daily work: review a new opportunity

1. Open **Opportunities** and search by grant title or funder.
2. Narrow the list with **Status** or **Pipeline stage** and use pagination if needed.
3. Select **View details**.
4. Compare the title, funder, deadline, award amount, eligibility, and requirements with the original funder notice.
5. Treat listed source-document names as references only: the current profile does not preview or download those files.
6. If program, cycle, or notes need correction, use **Edit details** where available. For other fields, contact the administrator or workflow owner; do not guess or silently progress inaccurate data.

Detailed instructions: [Find, review, and qualify a grant](workflows/review-and-qualify.md).

## Grant writers: confirm fit and qualify

**New Suspects → Prospects**

- Check eligibility, service area, program fit, restrictions, and funder requirements.
- Confirm the fit checkbox and choose **Move to Prospects**.
- If fit is uncertain, leave the record in its current stage and seek review.

**Prospects → Qualified**

Verify the timeline/cycle, amount, application due date, and decision process against the source notice. Check the verification confirmation and choose **Move to Qualified**. Missing or unverified facts should block progression, not be filled with estimates.

Later pipeline stages advance one step at a time. At **Award Notification**, a Grant Writer records **Won** or **Lost**. A lost record remains at that stage; only a won record can proceed to post-award stages.

> **Policy boundary:** The repository implements stage names and some transition checks. Detailed Grant Setup, Grant Activation, and Stewardship exit criteria remain subject to Foundation approval. Do not present proposed requirements as approved policy.

## Contributors: maintain tasks and applications

**Tasks**

- Use **Your next steps** in Grant pipeline to review open tasks and due dates.
- Add or update tasks linked to the relevant grant where appropriate.
- Mark a task complete only after the work is actually done.

**Applications**

- Open the grant profile and create an application for the correct cycle/year.
- Enter the requested amount when known.
- Update preparation status to reflect the real state of work.
- Use **Submitted** only after the application has actually been sent to the funder.

Saving Submitted records the team's status and submission date; it does not transmit the application or prove the funder received it. Keep external submission confirmation according to the Foundation's recordkeeping process.

Detailed instructions: [Track applications, decisions, and payments](workflows/applications-and-awards.md).

## Grant writers: record decisions and payments

- Record a decision only after an application is marked Submitted.
- For **Approved / awarded**, enter the confirmed award amount.
- For **Denied**, do not enter an award amount.
- Record a payment only when funds have actually been received for an approved application.
- Enter the actual receipt date and amount. Future dates are rejected, and cumulative receipts cannot exceed the award.

The dashboard is an operational record, not a bank reconciliation system. Verify the recorded totals against the Foundation's financial records.

## Reporting users: review and export

1. Open **Portfolio reporting**.
2. Apply cycle/year and date filters only when needed.
3. Select **Run report** and review application, decision, award, receipt, and outstanding totals.
4. Select **Export CSV** to download the currently filtered portfolio report.

The **Export** action in Grant pipeline is a different export for pipeline grant data. See [Run and export reports](workflows/reporting.md).

## Workspace administrators: access and support

- Provision identities through the organization's Supabase Auth process and assign the least-privilege application role.
- Admin role-management endpoints require an Admin with a current AAL2/MFA session.
- Keep at least two tested administrator accounts where organizational policy permits.
- Do not share passwords, session cookies, database URLs, service-role keys, or MFA setup secrets.
- If a user reports a 403, check role and MFA requirements before treating it as an application defect.
- For failed/dead-letter ingestion, use the documented retry process only after reviewing the run and source message.

See [Authentication and team roles](auth-and-roles.md), [Security and privacy](security-and-privacy.md), and [Operations runbook](operations.md).

## Common messages

| Message | What to do |
| --- | --- |
| 401 / sign-in required | Sign in again and reload the page. |
| 403 / forbidden | Your role or MFA assurance may not permit the action; ask an administrator to verify access. |
| 409 / conflict | Reload the record; it may have changed, a duplicate cycle may exist, or the transition may no longer be valid. |
| 422 / validation | Read the message and correct only information verified from the source. |
| Empty results | Clear filters, check pagination, confirm sign-in, and inspect any displayed error before assuming no records exist. |

For additional cases, use [Troubleshooting](troubleshooting.md).

## Screenshots and environment-specific details

Screenshots are intentionally not included in this guide. No authenticated staging environment and approved synthetic dataset were available for visual verification at the time of review. Do not substitute screenshots containing real child, family, applicant, donor, or confidential funder information.

When an approved staging environment is available, capture each workflow using a least-privilege test account and records visibly labeled **DEMO — SYNTHETIC**. Record the deployed commit and capture date. Recheck every label and permission before publishing screenshots; UI text and availability can differ between deployments.

## Related guides

- [First 10 minutes](quick-start.md)
- [Grant dashboard user guide](user-guide.md)
- [Demo walkthrough](foundation-demo-guide.md)
- [Demo acceptance checklist](demo-acceptance.md)
- [Glossary](glossary.md)
