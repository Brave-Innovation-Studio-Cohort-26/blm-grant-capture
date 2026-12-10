# Foundation / project-owner demo walkthrough

> **Document control** — Last verified: 2026-12-10 | Applicable revision: `5677272f336437547401b9a40ad292659c432b27` (repository baseline rechecked; no product release is declared) | Audience: Foundation leaders, project owners, and demo presenters | Owner: demo presenter / Foundation workflow owner (named owner and contact to be assigned).

## Purpose and audience

Use this walkthrough for a Foundation-facing demonstration. The goal is to show how the platform can help the Foundation organize funding opportunities and follow them through review, application, award, and stewardship. Keep the presentation focused on the Foundation's work and decisions, not implementation details.

This is a presenter guide, not evidence that staging is deployed or that every workflow has passed acceptance. Confirm the environment and demo records before presenting.

## Before the meeting

- Confirm the demo URL, environment owner, presenter account, and account role.
- Confirm the target environment contains only approved demo records or approved redacted data. Do not use live donor, applicant, child, family, or funder-sensitive information in screenshots or public materials.
- If using synthetic records, visibly label them **DEMO — SYNTHETIC**. Do not imply a synthetic funder, opportunity, application, award, receipt, deadline, or outcome is real.
- Confirm the UI labels and available program values in the actual demo environment. Do not assume a category exists because it appears in this guide.
- Sign in before the meeting and confirm the dashboard, opportunity detail, pipeline, application, reporting, and audit views you intend to show are accessible to the presenter role.
- Prepare a static screenshot or short explanation for any integration that has not passed a live acceptance run. Do not improvise a live Gmail/AI run during the core walkthrough.
- Keep a separate technical contact available for environment or integration issues.

## Presenter control sheet

Before screen sharing, keep this sequence visible to the presenter (not on the shared screen):

1. Confirm the environment banner/URL and the synthetic-data label.
2. Confirm the account role and open only the pages used in the story.
3. Keep the prepared opportunity/application record identifiers in private presenter notes.
4. Keep the approved fallback screenshots or offline copy available locally.
5. Agree on a technical stop signal with the operator. If a P0 safety or access issue appears, stop sharing rather than troubleshooting with sensitive data visible.

The suggested sequence below totals 12 minutes. Treat the timings as a rehearsal target, not a promise that every screen or integration is available.

## Suggested 12-minute walkthrough

### 1. Why the platform exists — 1 minute

**Navigate:** Overview.

**Say:** “The goal is to give the Foundation one organized place to review funding opportunities, decide which ones fit, track applications and awards, and keep the follow-through visible. That helps the team spend less time reconstructing status and more time delivering the Foundation's mission.”

**Show:** The overview and the main areas available in the current environment.

**Avoid claiming:** Automated discovery is complete, every opportunity is accurate, or the platform replaces human eligibility review.

### 2. Finding and reviewing funding — 2 minutes

**Navigate:** Opportunities, then open one prepared opportunity.

**Show:** Funder and opportunity details, deadline and amount where available, requirements, source-document filenames, and the review process.

**Say:** “The system helps collect and organize information. Staff still compare extracted details with the original funder notice before making a fit decision.”

**Emphasize:** A filename shown in the current UI is not the same as an in-dashboard document preview. Keep the original source notice available to verify facts.

### 3. Managing the pipeline — 2 minutes

**Navigate:** Grant pipeline.

**Show:** The nine lifecycle stages, stage counts, available filters, and one prepared opportunity's position.

**Say:** “The pipeline makes the team's next step visible. A record moves through the stages as staff review and confirm it; it is not a promise that every opportunity will become an award.”

**Policy boundary:** The current implementation enforces some transition rules. Detailed Grant Setup, Grant Activation, and Stewardship exit requirements remain subject to Foundation approval. Do not present proposed requirements as approved policy.

### 4. Applications and awards — 3 minutes

**Navigate:** A prepared grant profile and its Applications area.

**Show:** A cycle-specific application, preparation status, requested amount, decision/outcome, awarded amount, and receipt entries if the environment contains a valid prepared example.

**Say:** “The platform records the team's application progress and the outcome information it knows. Recording a Submitted status does not send an application to a funder or confirm that the funder received it. A recorded receipt represents a payment entry, not a bank reconciliation.”

**Emphasize:** Only show a receipt example when it belongs to a valid approved/funded application and the total receipts do not exceed the award.

### 5. Accountability and follow-through — 2 minutes

**Navigate:** Tasks, audit history, or portfolio reporting, depending on what the presenter role can access.

**Show:** A task owner/due date, an available audit trail, or a filtered portfolio report and CSV export.

**Say:** “The goal is to make important changes, responsibilities, and portfolio information easier to review. The audit trail records activity supported by the current implementation; it should not be described as a complete history of every possible field edit unless that has been verified.”

### 6. Close — 2 minutes

**Say:** “The value is a clearer path from discovering a funding opportunity to reviewing it, pursuing it, recording an outcome, and managing the obligations that follow. The next step is to validate the remaining workflow decisions with the Foundation and complete staging and operational acceptance.”

Invite feedback on:
- Which information is essential when deciding whether to pursue an opportunity?
- Who should approve key lifecycle decisions and exceptions?
- What must be visible during Grant Setup, Grant Activation, and Stewardship?
- Which reports or reminders would make the greatest difference to staff?

Capture decisions as requirements for review; do not treat discussion comments as approved policy without an identified decision owner.

## Presenter handoffs and difficult questions

Keep the Foundation presenter responsible for the business narrative and a technical operator responsible for environment/integration questions. The presenter should not improvise answers about security configuration, data retention, provider access, or recovery objectives.

| Question or situation | Safe response |
| --- | --- |
| “Does this submit the application to the funder?” | “No. The platform records the team's application status; submission and receipt confirmation happen through the funder's process.” |
| “Are these real opportunities or outcomes?” | “No. These records are clearly labeled synthetic and are used only to demonstrate the workflow.” |
| “Can the system guarantee eligibility or award success?” | “No. It organizes source information; Foundation staff verify eligibility and make the decision.” |
| “Is Gmail ingestion live?” | “We will only call it live if the separate provider acceptance run has been completed and evidenced. Otherwise, this walkthrough uses prepared records.” |
| “Are these backups tested and recoverable?” | “That is a separate operational acceptance item. We will not claim recovery readiness without an isolated restore test.” |
| “Can you change this rule now?” | “We will record the requested behavior and route it through the Foundation decision and change process rather than changing policy during the demo.” |

If a question requires an unverified fact, capture it as a follow-up with an owner; do not guess.

## Suggested demo story and record labels

Use a small set of clearly synthetic records to tell a coherent story. These are suggested labels only; they are not real funders or funding programs.

| Synthetic record label | Demonstration purpose |
|---|---|
| DEMO — Community Joy Grant | Early qualified opportunity |
| DEMO — Children's Experience Fund | Application preparation in progress |
| DEMO — Family Support Initiative | Approved award with valid sample receipt |
| DEMO — Bright Futures Fund | Lost/unsuccessful outcome |
| DEMO — Creative Moments Fund | Early prospect awaiting review |

Use only program categories actually supported by the running UI. If a category is not present, do not create or imply it solely for the demo.

## Safe fallback plan

| If this happens | Presenter response |
|---|---|
| Sign-in fails | Stop and use an approved, pre-captured redacted screenshot. Do not share credentials or bypass access controls. |
| Dashboard or API is unavailable | Explain that the environment is unavailable; use the approved offline walkthrough material. Do not describe the platform as live. |
| Opportunity details look incomplete | Explain that source verification is part of the workflow; use a prepared record with known source material. |
| Gmail or AI ingestion is not ready | Describe the intended intake flow at a high level or show approved test evidence. Do not trigger an untested live mailbox run. |
| A transition is blocked | Explain the validation/permission gate and show the prepared next-stage record. Do not change business rules during the meeting. |
| A report is empty or export fails | Use an approved pre-generated example only if it is clearly labeled with its data date and synthetic/redacted status. |
| A question concerns unapproved policy | Record it as a decision for the Foundation owner; do not promise a system behavior that has not been approved and implemented. |

## Meeting close and follow-up capture

Before ending the meeting, summarize:
- What the audience saw working in the recorded environment.
- What was shown using prepared evidence or offline material rather than a live integration.
- Which workflow or policy decisions remain open.
- Which issues are blockers versus follow-up enhancements.

Record each follow-up with the question/request, decision owner, technical owner (if different), due date, and the evidence or requirement needed to close it. Do not label an item “accepted” unless the authorized Foundation decision owner explicitly approves it.

## After the meeting

- Record questions, requested changes, and decisions separately.
- Identify the decision owner and due date for each policy question.
- Do not convert proposed workflow rules into implementation requirements until approved.
- Update the demo acceptance checklist with evidence and remaining blockers.
- Remove or reset synthetic records only through an approved, tested local/demo reset procedure. Never run ad hoc destructive SQL against a shared or production database.
