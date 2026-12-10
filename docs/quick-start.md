# First 10 minutes

> **Document control** — Last verified: 2026-12-09 | Applicable revision: `51035576d640e074a4eb5afbebd8db2fed75050a` (repository UI and API reviewed; hosted environment not verified) | Audience: first-time Foundation dashboard users | Owner: Foundation onboarding owner (individual/contact to be designated).

This guide is for Foundation staff using the dashboard, not for developers installing the service.

## Before you begin

- Use the organization account provided by your workspace administrator.
- Ask the administrator to confirm the dashboard URL and your assigned role.
- Keep the original grant email or notice available when reviewing extracted information. The dashboard lists source-document filenames but does not open or preview those files.
- Use only the approved organization environment. Do not upload confidential or personal information unless the Foundation has approved that data-handling workflow.

## Sign in

1. Open the dashboard URL supplied by your administrator.
2. If the Opportunities list asks you to sign in, enter your organization email and password in the sign-in form shown in that section.
3. If sign-in fails, retry once. If it still fails, contact the workspace administrator; do not send your password by email or chat.
4. After sign-in, confirm that opportunities and pipeline data load. Your role is displayed in the Grant pipeline heading.
5. If an authenticator prompt appears, follow the on-screen setup or verification steps. Administrator role-management actions require a verified authenticator session.

## Find your way around

- **Overview**: ingestion activity, bulk grant import, the Brave Like Me organization profile, program descriptions, and grant-fit reference criteria.
- **Grant pipeline**: the nine-stage lifecycle, pipeline totals, tasks, upcoming deadlines, a Stage guide, and Program/Cycle filters. Your assigned role is displayed here.
- **Opportunities**: search grant records, filter by pipeline stage or status, and use Previous/Next to browse results. Select **View details** to open a grant profile.
- **Grant profile**: review opportunity facts, requirements, source-document filenames, annual applications, application decisions, payments, status history, and pipeline actions.
- **Applications**: review application cycles. Select a row to reopen its grant profile.
- **Reporting**: filter portfolio reports by application year and date range, run the report, and export the filtered results as CSV.

Use the sidebar navigation. At widths of 860 pixels and below, the sidebar moves above the workspace content and becomes part of the page flow.

## Your first useful task

1. Open **Opportunities** and search for a grant or funder.
2. Filter by **Pipeline stage** or **Status** if needed. Use **Grant pipeline** for Program and Cycle filters.
3. Choose **View details** to inspect the grant profile.
4. Compare its title, funder, deadline, award, requirements, and source-document filenames with the original notice. The filenames are references only; the dashboard does not preview or download those files.
5. If program, cycle, or notes need correction, use **Edit details** in the pipeline actions. Other grant fields are not editable through that control; ask the administrator or workflow owner how to correct them.
6. Follow [Find, review, and qualify a grant](workflows/review-and-qualify.md) before changing pipeline stages. Fit confirmation and qualification are human decisions, not automatic scores.

## Import grant opportunities

Contributors and higher roles can prepare a bulk-import preview from the **Import grant opportunities** panel on Overview:

1. Choose a CSV, XLSX, PDF, DOCX, or TXT file (maximum 10 MB). CSV/XLSX files should include a title or opportunity column.
2. Select **Upload and preview**. Review accepted rows, rejected rows, warnings, and duplicate/match dispositions.
3. Select **Confirm and save to Supabase** only after reviewing the preview. The preview step does not write records to the opportunities table.
4. Check the import result and search for the new or matched opportunities.

Do not upload a file containing information the Foundation has not approved for this system. See [Bulk grant import](bulk-grant-import.md) for the supported data contract and limitations.

## Know what your role permits

- **Viewer**: read opportunities, pipeline, applications, and reports; export data.
- **Contributor**: Viewer access plus routine opportunity and task changes, application creation/preparation, and bulk grant import.
- **Grant Writer**: Contributor access plus fit confirmation, qualification, award outcomes, application decisions, and payment recording.
- **Admin**: Grant Writer access plus role administration and failed/dead-letter ingestion retry. Role administration requires a verified authenticator session.

If a control is missing or disabled, ask an administrator to confirm your role. Do not share account credentials. See the [role guide](user-guide.md#roles) for the full capability summary.

## If something looks wrong

Read [Troubleshooting](troubleshooting.md). Do not assume an empty list means no grants exist: first check filters, sign-in state, and the displayed error. If the API or Supabase connection is unavailable, contact the workspace administrator rather than repeatedly submitting changes.

> Screenshots are not included yet: no authenticated staging environment was available to verify screenshots against an approved synthetic dataset. The control names and responsive behavior in this guide were checked against the repository UI at the revision listed above.
