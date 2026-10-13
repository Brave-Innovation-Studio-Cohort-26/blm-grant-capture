# Automation Team — Operating Guide

 ## 1\. Why We Have an Automation Team

 Our job is to find repetitive, time-consuming, or error-prone work and determine whether automation or AI can make it easier, faster, or more consistent.

 We are not trying to automate everything.

 We are trying to **make the organization work better**.

---

 # 2\. How We Work

 Every automation follows the same basic path:

 **IDEA → PLAN → BUILD → TEST → DOCUMENT → LAUNCH → MONITOR → IMPROVE**

 Nothing goes directly from an idea to production.

---

 # 3\. Before We Build

 For every automation, answer five questions:

 ### What problem are we solving?

 Describe the current problem in plain language.

 ### Who does this work today?

 Identify the people or department involved.

 ### What happens today?

 Document the current process.

 ### What should happen instead?

 Describe the desired result.

 ### What could go wrong?

 Identify important risks, especially around data, AI, permissions, and human decisions.

---

 # 4\. Every Automation Needs an Owner

 Each automation must have:

 **Business Owner**\
 The person responsible for the business process.

 **Technical Owner**\
 The person responsible for maintaining the automation.

 **Backup**\
 Someone who can step in if the primary owner is unavailable.

---

 # 5\. Our Automation Documentation

 Every important automation gets one documentation page.

 That page answers:

 - What does it do?
- Why does it exist?
- What starts it?
- What systems does it use?
- What information does it process?
- What does it produce?
- Where does AI fit?
- Where is human approval required?
- What happens if it fails?
- How do we test it?
- Who owns it?
- When was it last changed?

 **If someone new joined the team tomorrow, they should be able to understand the automation from this page.**

---

 # 6\. AI Rules

 When we use AI:

 - AI does not automatically mean "correct."
- Important facts must be verified.
- AI must not invent information.
- Missing information should be identified rather than guessed.
- Human approval is required where judgment or organizational responsibility is involved.
- AI should not independently make commitments on behalf of the organization unless specifically authorized.

---

 # 7\. Production Rules

 Before an automation goes live:

 - [ ] Purpose is documented
- [ ] Owner is assigned
- [ ] Workflow is documented
- [ ] Data is understood
- [ ] Security/access is reviewed
- [ ] Testing is complete
- [ ] Failure handling is understood
- [ ] Human approval points are defined
- [ ] Documentation is complete

---

 # 8\. When Something Breaks

 Don't just fix it and move on.

 Record:

 **What happened → Why it happened → What we did → How we prevent it next time**

 If the problem is likely to happen again, add it to the troubleshooting documentation.

---

 # 9\. How We Handle Changes

 When someone changes an automation:

 1. Understand the current workflow.
2. Make the change.
3. Test it.
4. Confirm that existing functionality still works.
5. Deploy it.
6. Update the documentation.
7. Record the change.

---

 # 10\. New Team Members

 A new team member should first:

 1. Read this guide.
2. Review the system map.
3. Review the automation list.
4. Review the automations they will work on.
5. Learn our tools and permissions.
6. Shadow an existing automation.
7. Make a small documentation change.
8. Then begin making workflow changes.

---

 # 11\. Our First Project

 Our first documented automation will be:

 **AUTO-001 — GrantStation Grant Intake**

 The initial goal is simple:

 **GrantStation Email → Automation → AI extracts information → Grant record → Staff review**

 We will use this project to establish our automation standards before expanding into more advanced AI workflows.

---

 # 12\. The Golden Rule

 ### Build it so someone else can understand it.

 The person who builds an automation today may not be the person maintaining it next year.

 Our documentation is how we preserve that knowledge.

 ## Then I'd give the team just one template

 Don't create ten different forms yet. Use this for **every automation**:

 Automation One-Page Documentation Template✓

# AUTO-XXX — \[Name\]

 ## What does it do?

 \[Plain-language explanation\]

 ## Why does it exist?

 \[Business problem being solved\]

 ## Who owns it?

 **Business Owner:**\
 **Technical Owner:**\
 **Backup:**

 ## How does it work?

 **Trigger:**\
 What starts it?

 **Steps:**

 1.
2.
3.
4.

 **Output:**\
 What does it produce?

 ## What systems does it use?

 -
-
-

 ## What data does it handle?

 \[Describe the information involved\]

 ## Does AI participate?

 **Yes / No**

 If yes:

 **What does AI do?**

 **What information can it use?**

 **What must it not do?**

 ## Where does a human need to review?

 \[Describe approval points\]

 ## What happens if it fails?

 \[Basic recovery instructions\]

 ## How do we test it?

 \[Basic test procedure\]

 ## Current Status

 **Planned / Building / Testing / Production / Paused / Retired**

 ## Last Updated

 \[Date\]

 ## Change Notes

 \[Brief record of important changes\]

 ### And this is what I'd do next

 Don't spend another week building documentation.

 Have the team take **one real automation** and fill out that template together.

 For example:

 > **AUTO-001 — GrantStation Grant Intake**

 Once you've done that, you'll immediately see what information your team actually needs. **Then we can turn that into your permanent documentation standard.**

 If you're using **Notion, Google Drive, or Confluence**, I can also restructure this specifically for that platform so the team can copy it in as the actual folder/page structure.