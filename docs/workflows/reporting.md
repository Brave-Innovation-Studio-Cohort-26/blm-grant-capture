# Workflow: review and export reports

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `5677272f336437547401b9a40ad292659c432b27` (repository UI, reporting API, and CSV export reviewed; hosted environment and Foundation reporting policy not independently verified) | Audience: Foundation staff and reporting users | Owner: Foundation reporting/workflow owner (individual/contact to be designated).

## Run a portfolio report

1. Open **Portfolio reporting** on the Overview page.
2. Optionally enter an **Application year**.
3. Optionally enter **Submitted or created from** and **Through** dates. These filter on the application's activity date: its submission date when present, otherwise its creation date.
4. Select **Run report**.
5. Review the summary and breakdowns.
6. Select **Export CSV** to download the report using the same filters.

If the start date is later than the end date, the API rejects the request. If no application records match, the dashboard displays an empty-result message. Clear filters and confirm that application records exist before concluding that the portfolio has no activity.

## Understand the report measures

The summary includes:

- **Applications:** all matching application-cycle records.
- **Submitted:** matching records with a submission date.
- **Denied** and **Approved / awarded:** applications with those recorded outcomes.
- **Awarded:** sum of recorded award amounts for approved applications.
- **Received:** sum of payment/receipt entries for approved applications.
- **Outstanding:** awarded amount less recorded receipts for approved applications.
- **Potential requested (pending):** requested amounts for applications whose outcome is still pending.

Breakdowns are provided by application cycle, program, draft status, and outcome. These are application-record counts and amounts, not a reconciliation to bank statements or funder portals. Received totals depend on the accuracy and completeness of manually recorded receipts.

## Export the portfolio CSV

Select **Export CSV** in Portfolio reporting. The export includes application cycle, grant, funder, program, draft status, outcome, submitted and decision dates, requested and awarded amounts, received amount, and outstanding amount. Currency columns are expressed in USD. The export uses the same application-year and date filters as the on-screen report.

The CSV export is distinct from the **Export** action in Grant pipeline, which downloads opportunity/pipeline data rather than the application portfolio report.

If the CSV does not download, confirm sign-in and report access, then try once more. For persistent errors, contact the workspace administrator. The report endpoints require an authenticated user; the repository implementation does not define separate Viewer/Contributor/Grant Writer report restrictions.
