# Workflow: track applications, decisions, and payments

> **Document control** — Last verified: 2026-11-17 | Applicable revision: `851b648` (source baseline; business policy pending approval where noted) | Audience: contributors, grant writers, and admins | Owner: Foundation grant workflow owner (individual/contact to be designated).

## Start an application cycle

1. Find the grant in **Opportunities** and open its grant profile.
2. Under **Applications by year**, enter the application cycle/year.
3. Enter the requested amount if known, then select **Start application**.
4. If the cycle already exists for that grant, the service rejects the duplicate. Open the existing cycle instead.

Contributors, grant writers, and admins can create applications. Viewers cannot.

## Update preparation status

1. Open the grant profile or select the application row in **Grant applications**.
2. Choose the most accurate status: Not started, Drafting, Internal review, Ready to submit, Submitted, Blocked, or Withdrawn.
3. Update the requested amount if needed.
4. Select **Save status**.

Only mark **Submitted** after the application has actually been sent to the funder. The dashboard records the date when you save that status; it does not submit the application or prove receipt by the funder. Capture any external confirmation using the organization's approved recordkeeping process.

## Record a decision

After the application has been marked Submitted:

1. A grant writer or admin opens the application.
2. Select **Approved / awarded** or **Denied**.
3. For approval, enter the awarded amount. For denial, leave award amount empty.
4. Select **Record decision** and verify the outcome and amount.

The service prevents decisions before submission, requires an amount for approval, and does not allow a second decision to overwrite the first. If a decision was entered incorrectly, contact the administrator/workflow owner for the approved correction process.

## Record payments received

For an approved application with an outstanding balance:

1. Open the application in the grant profile.
2. Enter the installment amount, the actual received-on date, and an optional note.
3. Select **Record payment**.
4. Confirm the receipt appears in the payment list and that Received/Outstanding totals update.

The received date cannot be in the future and cumulative receipts cannot exceed the recorded award. Record only funds actually received; do not treat an award notice as a payment.

## Understand amounts

- **Requested**: what the organization asked for.
- **Awarded**: what the funder approved.
- **Received**: sum of payment records entered.
- **Outstanding**: awarded amount less recorded receipts.

For reporting, see [Run and export reports](reporting.md).


## Prepare an application workspace

Open an existing application cycle from its grant profile and choose **Open application workspace**. The workspace provides:

- **Supporting documents:** upload private application files (PDF, DOC/DOCX, XLS/XLSX, CSV, TXT, PNG, JPG) up to 15 MiB. Documents are scoped to the application and can be downloaded from its workspace.
- **Budget builder:** save a new, versioned budget using line items with category, description, and amount. The server validates amounts and updates the application's requested amount to the saved budget total.
- **Final package:** generate a ZIP containing a manifest, latest saved budget, and application documents. The package is retained as a private application document.
- **Funder portal handoff:** save the official HTTPS portal URL on the application, then open it from the workspace in a new tab. The grant writer signs in, completes the funder's form, attaches the generated package as requested, and submits directly to the funder. The link is filled in automatically when the daily search finds a confirmed page; check it before applying, and save a different one to replace it permanently.
- **Submission evidence:** after the portal confirms receipt, record the actual channel, destination, timezone-aware submission timestamp, confirmation reference or uploaded receipt, and optional package document. Confirm explicitly that the application was actually sent. Only this workflow changes the status to Submitted.
- **Funder correspondence:** log incoming/outgoing contacts and optional follow-up dates.
- **Award obligations:** after an award decision, add reporting/deliverable obligations and due dates.

The portal handoff remains a human task: the workspace stores and opens the portal URL and records submission evidence, but does not log in to funder portals, fill funder forms, or send email. A generated ZIP is a working package, not a guarantee that a funder's unique form, signatures, or attachments are complete. Review funder instructions and the final package before submission.

The new workspace schema migration must be applied to the target Supabase project before using these routes. Do not apply it directly to production without the normal backup and release approval process.


## Shared organization information and internal approval

The application workspace also provides a reusable organization profile (legal name, mission, EIN, address, contact details, programs, and standard answers). An administrator maintains the shared profile; grant writers can read it while preparing applications.

Narrative sections are saved as immutable versions for each application. The latest version is loaded into the editor when the workspace opens. Use the browser's print dialog to save a printable copy; this is a narrative export, not a funder-specific application form or guaranteed PDF layout.

For internal review, set the application preparation status to **Internal review**. An administrator other than the application creator records **Changes requested** or **Approved for submission**, with comments. The application cannot move to **Ready to submit** until the latest review decision is approved. If changes are requested, revise the narrative and submit it for another review. The review history is retained for accountability.

The review policy currently enforces an administrator approval and separation between creator and approver. Foundation leadership should confirm whether this is the intended policy before production rollout.
