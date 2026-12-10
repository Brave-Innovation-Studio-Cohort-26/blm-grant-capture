# Workflow: track applications, decisions, and payments

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `5677272f336437547401b9a40ad292659c432b27` (repository UI, application API, and authorization rules reviewed; hosted environment and Foundation policy not independently verified) | Audience: Contributors, Grant Writers, and Admins | Owner: Foundation grant workflow owner (individual/contact to be designated).

## Start an application cycle

1. Find the grant in **Opportunities** and select **View details**.
2. In the grant profile, find **Applications by year**.
3. Enter the application year (2000–2200) and the requested amount, if known.
4. Select **Start application**.
5. If an application already exists for that grant and cycle, the service rejects the duplicate. Reopen the existing application instead.

Contributors, Grant Writers, and Admins can create applications. Viewers can read applications but cannot create or update them.

## Update preparation status

1. Open the grant profile. The **Grant applications** table also lets you select an application row to reopen its grant profile.
2. Choose the most accurate status: **Not started**, **Drafting**, **Internal review**, **Ready to submit**, **Submitted**, **Blocked**, or **Withdrawn**.
3. Update the requested amount if needed.
4. Select **Save status**.

Only mark **Submitted** after the application has actually been sent to the funder. Saving this status records a submission date; the dashboard does not transmit the application or verify that the funder received it. Preserve the funder's confirmation through the Foundation's approved recordkeeping process.

Contributors, Grant Writers, and Admins can update preparation status. A decided application cannot have its draft status changed through the normal API workflow.

## Record a decision

After the application has been marked Submitted:

1. A Grant Writer or Admin opens the application in the grant profile.
2. Select **Approved / awarded** or **Denied**.
3. For approval, enter the awarded amount. For denial, leave the award amount empty.
4. Select **Record decision** and verify the displayed outcome and amount.

The service rejects decisions before submission, requires an amount for approval, and rejects an award amount for a denial. A recorded decision cannot be overwritten through the normal workflow. If a decision was entered incorrectly, contact the administrator/workflow owner for an approved correction process; do not create a second application to conceal the error.

## Record payments received

For an approved application with an outstanding balance:

1. Open the application in the grant profile.
2. Enter the installment amount, actual **Received on** date, and an optional note.
3. Select **Record payment**.
4. Confirm the installment appears in the payment list and that Received and Outstanding totals update.

The API accepts only positive payment amounts, rejects future received dates, and prevents cumulative receipts from exceeding the recorded award. Record only funds actually received; an award notice is not a payment. The interface calls these entries payments, while the data model/reporting treats them as receipt records.

## Understand the amounts

- **Requested:** the amount entered for the application.
- **Awarded:** the amount recorded for an approved decision.
- **Received:** the sum of payment/receipt entries recorded against that application.
- **Outstanding:** awarded amount less recorded receipts (never below zero).

Application changes and receipt creation are written to the audit history. The application profile's **Status history** shows status/outcome changes, while audit records provide the broader accountability trail.

For portfolio totals and exports, see [Run and export reports](reporting.md).
