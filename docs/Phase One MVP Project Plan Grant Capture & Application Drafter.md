# Phase One MVP Project Plan

*Grant Capture & Application Drafter for Brave Like Me Foundation. Prepared October 7, 2026. Status: draft for team approval.*

> Historical planning draft. Its Railway, Django, and earlier schema assumptions
> are superseded by the active Vercel/Supabase application in `dashboard_2/`.
> For current setup and deployment steps, use [`dashboard_2/README.md`](../dashboard_2/README.md).

## 1. How to use this plan

This plan turns Phase One into six two-week sprints that a team of beginners can follow step by step. Every task has sub-tasks, a clear 'done when', and links for learning how to do it.

| Reader | Start with |
| --- | --- |
| CEO and sponsor | Sections 2, 3, 12 and 13 |
| Product owner and project lead | Everything |
| Developers | Sections 5 to 11 and the appendices |
| Grant team | Sections 2 and 4, plus the tasks marked Grant writer in Sprints 4 to 6 |

**Companion file:** phase-one-task-tracker.xlsx. It holds the same 41 tasks and 258 sub-tasks ready to import into monday.com, a sprint summary that adds up the hours, and a library of every learning link. Task numbers match (task S2-T3, sub-task S2-T3.1).

**Three working rules**

- **One-hour rule.** If you are stuck for more than an hour, ask. Asking early is expected.
- **Small steps.** Every task ends with something you can show to someone.
- **Nothing goes to a funder automatically.** The grant writer reviews and submits everything.

## 2. The MVP at a glance

**Goal.** Capture every GrantStation alert, extract each grant with AI, check the result with code, score it against the Brave Like Me profile, and give the grant team a ranked list and first drafts to review.

| In the MVP | Not in the MVP (Phase Two) |
| --- | --- |
| Read alerts from one GrantStation Gmail label | Automatic submission (the writer always submits) |
| Store each email unchanged in a Railway bucket | Deadline calendar and reminders beyond the weekly digest |
| Extract every grant in an email with Gemini | Other alert sources or website monitoring |
| Code checks that catch wrong dates and amounts | Funder asset-size lookups ($10M+ preference) |
| Merge repeat sightings into one opportunity | Learning from the writer's edits |
| Eligibility gate and a 0 to 10 fit score with reasons | Following links to read funder pages in full |
| Ranked list in Django admin and a monday.com board |  |
| First drafts for the grants the team selects |  |
| Accuracy measured against a labelled test set |  |

### Success measures

| Measure | How it is measured | Target |
| --- | --- | --- |
| Grant detection recall | Labelled test set (S4-T1, S4-T2) | 1.00, the schema's own target |
| Deadline accuracy | Labelled test set | \[\_\_%\] |
| Amount accuracy | Labelled test set | \[\_\_%\] |
| Missed alerts | Heartbeat check and weekly spot check in the trial | 0 in \[\_\_\] weeks |
| Agreement with the team's own decisions | S5-T7 | \[\_\_%\] |
| Writer time per application | Before and after, same writer | \[baseline \_\_ h, target \_\_ h\] |

Targets in brackets are for the product owner and grant team to set after the first evaluation in Sprint 4. They are left blank on purpose rather than guessed.

### Timeline (indicative)

| Sprint | Weeks | Name | Goal | Demo at the end |
| --- | --- | --- | --- | --- |
| 0 | 1 to 2 | Learning fortnight | Everyone reaches the skills checkpoint in Section 9 | Each person shows their checkpoint |
| 1 | 3 to 4 | Foundation | A secure, deployed Django app connected to the live database, with login, tests and a working board | Log in to production, browse the 11 tables in admin, show a passing CI run |
| 2 | 5 to 6 | Capture | Every alert stored once in the bucket and recorded, on a schedule, with a heartbeat | Test alert appears in admin; pause the schedule and show the alarm |
| 3 | 7 to 8 | Understand | Each email becomes validated sightings from Gemini, with every call logged | Process a real alert; show evidence quotes and one quarantined result |
| 4 | 9 to 10 | Trust | Accuracy measured; sightings merged into opportunities; funders matched | Run the evaluation; one grant merged from three emails |
| 5 | 11 to 12 | Decide | Gate and score; ranked list in admin and monday.com | Ranked list, mark Pursue, monday item appears, digest sent |
| 6 | 13 to 14 | Ship | Drafts, review workflow, security hardening, launch | Alert to approved draft; runbook fire drill; go-live checklist signed |

If Sprint 0 starts the week of October 19, 2026, and the team allows about two weeks for Thanksgiving and year-end, go-live lands around early February 2027. This is an estimate built on the capacity assumption in Section 7, so re-plan after Sprint 1 using real speed.

## 3. Decisions to confirm before Sprint 1

These choices change the work. Each has a recommendation, so the team can approve quickly or push back.

| ID | Decision | Recommendation and why | Decide by |
| --- | --- | --- | --- |
| D1 | One web framework | **Django only.** Drop FastAPI from the earlier structure. Beginners learn one framework, Django admin gives the grant team review screens without building a front end, and Django provides logins and permissions. Keep pipeline code in plain Python packages so it does not depend on any framework. | Before Sprint 1 |
| D2 | Which AI model | **Gemini first**, behind an interface (S3-T3). OpenAI is the fallback, and Claude plugs into the same interface when access arrives. Switching then costs a few hours, not a rewrite. | Before Sprint 3 |
| D3 | How emails are read | **Gmail API, read-only scope.** Zapier would pass fields but not the raw email, and the raw email is needed for evidence checks and reprocessing. It would also add a second system to debug. | Before Sprint 2 |
| D4 | Where the grant team works | **Django admin for review, monday.com for tracking.** The pipeline pushes eligible grants to a board the team already knows. | Before Sprint 5 |
| D5 | Capacity | Assumed **3 builders, about 15 productive hours each per week, two-week sprints** (90 hours per sprint). Replace with real numbers; the tracker recalculates. | Before Sprint 1 |
| D6 | Drafting in the MVP | Keep a **first version in Sprint 6**, as the MVP deck promised. If Sprints 1 to 5 slip, move drafting to Phase Two and use Sprint 6 for hardening and launch only. | End of Sprint 4 |
| D7 | Following links | Confirm GrantStation's terms allow it **before S3-T6**. If unclear, store the link only. | Before Sprint 3 |
| D8 | Profile conflicts | Grant team resolves the items in Section 4 before S5-T1. | Before Sprint 5 |
| D9 | PDF attachments | Check whether real alerts contain PDFs. If none, skip all PDF work. | Sprint 2 |
| D10 | Backups | Railway's documentation says buckets have **no automatic backups or snapshots**. Approve a weekly copy of the bucket to a second location and a daily Postgres backup. | Before Sprint 2 |
| D11 | Sending email | Pick a transactional email provider for the weekly digest. Do not send from the read-only Gmail login. | Before Sprint 5 |
| D12 | Environments | Three: local, **staging**, production. Test every change on staging first. | Before Sprint 1 |
| D13 | Account owners | Name one owner each for the Gmail mailbox, Google Cloud, Railway, Gemini billing and monday.com. Prefer organization-owned accounts over personal ones. | Before Sprint 1 |

## 4. Conflicts between the live schema and the organization's guidelines

The schema's seed profile (match\_profile version 1) and the guidelines document the team supplied disagree in several places. Settle these in S5-T1, and check the first two earlier because they affect which alerts arrive at all.

| Topic | Organization's guidelines | Live schema | Action |
| --- | --- | --- | --- |
| States | Focus cities include Baltimore, MD | States are IN, KY, LA, OH, CT; Maryland is missing | Add Maryland, or record why not |
| Focus areas | Book Programs and Literacy is a core program (Brayden's Books) | No literacy or education label in the focus areas | Add GrantStation's matching label if one exists, **and check the GrantStation saved search itself**, because alerts are pre-filtered by it and literacy grants may never arrive |
| Lead time | Apply within 2 to 4 months | At least 31 days before the deadline | Decide the minimum and the preferred window |
| Award size | $10k to $50k | min\_award not set | Set it |
| Disqualifiers | Missed deadline, adults only, pet adoption, outside network, $1M budget+ | Hard exclusions: religious funders, matching funds, re-granting | Merge into one agreed list; define 'outside network' and '$1M budget+' |
| Applicant details | EIN 92-1218185 given; nonprofit status not stated | Org type, EIN, annual budget 'still to confirm' | Confirm legal name and status |
| Funder size | Prefer $10M+ in managed assets | No column for it | Leave out of the MVP, or add a field later |
| Score scale | 1 to 10 or 5 stars | 0 to 100 | Show score divided by 10 |

## 5. Tech stack

| Layer | Tool | Role in the MVP | Notes |
| --- | --- | --- | --- |
| Language | Python 3.13 | All code | Works with Django 5.2 |
| Web, admin, logins | **Django 5.2 LTS** | Review screens, permissions, management commands | Supported until April 2028; Django 6.0's support window is shorter, so the LTS suits a small team. Confirm on the Django download page when you start |
| Database | Railway PostgreSQL 18 | The 11 tables, plus new ones in migrations 002 and 003 | Use psycopg 3; enable pg\_trgm for fuzzy matching |
| File storage | **Railway Bucket** | Raw .eml files | Private, S3-compatible, use boto3; no automatic backups |
| Scheduling | Railway Cron | Runs fetch and process jobs | UTC time; shortest gap 5 minutes; the job must exit or the next run is skipped |
| Reading email | Gmail API | Read-only access to one label | Libraries: google-api-python-client, google-auth-oauthlib |
| AI | **Gemini** (google-genai), OpenAI SDK as fallback, Claude later | Extraction, scoring, drafting | One LLMClient interface; structured output with Pydantic |
| Data contracts | Pydantic | Defines valid model output | Also used by the validators |
| Text and matching | Python email, Beautiful Soup, dateparser, RapidFuzz, httpx | Parsing, date checks, fuzzy matching, links | PyMuPDF or pypdf only if PDFs exist |
| Quality | pytest, pytest-django, ruff, pre-commit, moto | Tests and formatting | Fake Gmail, fake LLM and fake S3 keep tests free and fast |
| Source control and CI | GitHub and GitHub Actions | Pull requests, automatic checks | Branch protection on main |
| Tasks and automation | **monday.com** | Dev sprint board; grant-team opportunity board; automations | Zapier optional, see S5-T5 |
| Monitoring | Sentry, Healthchecks.io | Error alerts and the heartbeat | Free tiers may be enough; confirm |
| Email sending | Provider to choose (D11) | Weekly digest | Not the Gmail login |
| Documents | python-docx | Export approved drafts | Sprint 6 |

**Added to your list:** GitHub and Actions, pytest, ruff and pre-commit, Pydantic, boto3, Sentry, Healthchecks, a staging environment, an email provider, python-docx, and (optional) Docker for local work.

## 6. How the system fits together

```
Gmail label --> fetch_alerts (cron) --> bucket (.eml) + ingested_messages
  --> process_messages --> extraction_runs --> sightings
  --> validation (pass / quarantine) --> merge --> opportunities (+ funders, dates)
  --> gate + score --> fit_scores --> ranked list in Django admin
  --> monday.com board + weekly digest --> Pursue --> Select N
  --> draft --> writer review --> writer submits (human)
```

| Stage | Code package | Tables | Sprint |
| --- | --- | --- | --- |
| Capture | ingestion | ingested\_messages, processing\_errors | 2 |
| Extract | extraction, llm | extraction\_runs, sightings | 3 |
| Validate | validation | validation\_results | 3 |
| Measure | evaluation | golden\_messages, golden\_extractions, eval\_runs, eval\_field\_errors | 4 |
| Merge | opportunities | opportunities, opportunity\_dates, funders, funder\_aliases | 4 |
| Decide | scoring | match\_profile, fit\_scores | 5 |
| Draft and review | drafting | source\_documents, applications, review\_events | 6 |

## 7. Team, roles and capacity

| Role | Name | Responsibilities | Time |
| --- | --- | --- | --- |
| Executive sponsor (CEO) | \[name\] | Approves scope and budget; unblocks access; attends demos | 45 minutes per sprint |
| Product owner | \[name\] | Sets priorities; answers questions within 2 working days; accepts finished work | 3 to 4 hours per week |
| Tech lead or mentor | \[name\] | Reviews every pull request; pairs on the larger tasks (marked Lead dev) | 6 to 8 hours per week |
| Developers A, B, C | \[names\] | Build the tasks | About 15 hours per week each |
| Grant writer | \[name\] | Labels the test set; defines 'fit'; user testing | 4 to 6 hours per week in Sprints 4 to 6 |
| Account admin | \[name\] | Owns Gmail, Google Cloud, Railway and billing access | As needed |

**Biggest staffing risk:** a beginner team with no experienced reviewer. If the organization has no one, arrange an outside reviewer for pull requests and the Lead dev tasks before Sprint 1.

| Activity | Sponsor | Product owner | Tech lead | Developers | Grant writer |
| --- | --- | --- | --- | --- | --- |
| Approve scope and budget | A | R | C | I | C |
| Sprint planning | I | A | R | R | C |
| Build tasks | I | I | A | R | I |
| Review code |  |  | A and R | R |  |
| Label the test set |  | A | C | R | R |
| Define fit rules | I | A | C | I | R |
| User testing and go/no-go | A | R | C | C | R |

R = does the work, A = accountable, C = consulted, I = informed.

## 8. How we work

### 8.1 Sprint rhythm

| Meeting | When | Length | Purpose |
| --- | --- | --- | --- |
| Planning | Monday, week 1 | 90 min | Pick tasks that fit capacity; confirm each is Ready |
| Stand-up | Daily (written updates are fine) | 15 min | Done yesterday, doing today, blocked on |
| Refinement | Mid-sprint | 30 min | Prepare next sprint's tasks |
| Demo | Friday, week 2 | 45 min | Show working software to the grant team and sponsor |
| Retrospective | After the demo | 30 min | One thing to keep, one to change |

### 8.2 monday.com setup

1. Import the first tab of the tracker. monday imports only the first tab of an Excel file, so the task list is deliberately first.
2. monday does not import sub-items from Excel. Sub-tasks arrive as normal items marked Type = Sub-task. Either filter them out, or convert them to sub-items by hand after import. A small script using the monday API is a good stretch task.
3. Excel import does not support people, dropdown or timeline columns. Add an **Owner** (people) column after the import.
4. Create one group per sprint and the statuses: Backlog, Ready, In progress, In review, Blocked, Done.
5. Start with four automations: notify the tech lead when an item becomes **Blocked**; notify the reviewer when an item becomes **In review**; notify the owner when a due date arrives; post a weekly board summary.

### 8.3 Git workflow

- Branch names: S2-T3-store-raw-email. One branch per task.
- Keep pull requests under about 300 changed lines. Small reviews are fast and safe.
- One reviewer must approve. Squash and merge. The main branch always deploys cleanly.
- Main deploys to **staging** automatically. A person promotes to production.

### 8.4 Definition of Ready (before a task starts)

- [ ] The task and its sub-tasks are understood by the person taking it
- [ ] Dependencies are done
- [ ] Access and credentials needed are available
- [ ] Learning links have been skimmed

### 8.5 Definition of Done (before a task moves to Done)

- [ ] All sub-tasks ticked and the 'done when' statement is true
- [ ] Tests written and passing in CI
- [ ] Pull request reviewed and merged
- [ ] No secrets in the code or the history
- [ ] README or runbook updated if behavior changed
- [ ] Demonstrated to the product owner

### 8.6 Using AI assistants (ChatGPT, Gemini, Claude later)

They are excellent tutors and reviewers, and they make beginner mistakes faster if used blindly.

- **Do:** ask for explanations, tests, error-message help and code review. Ask 'why' as often as 'how'.
- **Do not paste:** passwords, API keys, tokens, real alert emails containing personal data, or board member information.
- **Always:** run the tests, and understand a change before committing it. Say in the pull request when AI helped.
- **Check package names on PyPI** before installing anything an assistant suggests. Invented package names exist.

### 8.7 Decision log

Keep docs/decisions.md in the repository. Each entry: date, decision, why, alternatives rejected. Decisions D1 to D13 are the first entries.

## 9. Beginner learning path (Sprint 0, about 30 to 35 hours each)

Do this in the two weeks before Sprint 1. It is not counted in the sprint hours. Pair up, and move on once you can show the checkpoint.

| Step | Skill | Learn from | Time | Checkpoint to show |
| --- | --- | --- | --- | --- |
| 1 | Python basics | [CS50P](https://cs50.harvard.edu/python/) weeks 0 to 4, or [Automate the Boring Stuff](https://automatetheboringstuff.com/) chapters 1 to 8; plus the [official tutorial](https://docs.python.org/3/tutorial/) and [virtual environments](https://docs.python.org/3/tutorial/venv.html) | 12 h | A script that reads a text file and counts lines containing a word |
| 2 | Git and GitHub | [Pro Git](https://git-scm.com/book/en/v2) chapters 1 to 3; [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow) | 3 h | A branch, a pull request and a merge |
| 3 | Django | [Django tutorial](https://docs.djangoproject.com/en/stable/intro/tutorial01/) parts 1 to 4 (gentler start: [Django Girls](https://tutorial.djangogirls.org/)) | 8 h | The polls app running locally with the admin |
| 4 | SQL basics | [PostgreSQL tutorial](https://www.postgresql.org/docs/current/tutorial.html) chapters 2 and 3 | 3 h | A SELECT with a JOIN and an INSERT |
| 5 | Reading API docs | [Gmail API Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python), read only | 2 h | Explain what a token and a scope are |
| 6 | Testing | [pytest getting started](https://docs.pytest.org/en/stable/getting-started.html) | 2 h | Three passing tests for a small function |
| 7 | AI basics | [Gemini quickstart](https://ai.google.dev/gemini-api/docs/quickstart) and [structured output](https://ai.google.dev/gemini-api/docs/structured-output) | 2 h | Turn a paragraph into valid JSON |

After this, learn just in time: every task below lists the specific pages to read.

## 10. Sprint plans

Hours are beginner-paced estimates for the whole task, including tests and review. Tasks marked Lead dev should be done by, or paired with, the most experienced builder. Tick the boxes as you go.

### Sprint 1: Foundation (weeks 3 to 4)

**Goal:** A secure, deployed Django app connected to the live database, with login, tests and a working board. **Planned:** 72 h of 90 (lighter on purpose: set-up and learning). **Demo:** Log in to production, browse the 11 tables in admin, show a passing CI run and the board.

#### S1-T1 Team setup and learning path

*All · 8 h · no dependencies*

Give every person access, tools and the shared baseline skills.

- [ ] S1-T1.1 Create the GitHub repository with README, .gitignore and branch protection
- [ ] S1-T1.2 Install Python 3.13, Git and VS Code on every laptop
- [ ] S1-T1.3 Create a virtual environment and run a hello-world script
- [ ] S1-T1.4 Complete the Python basics checkpoint
- [ ] S1-T1.5 Complete Django tutorial parts 1 to 4 and show it running
- [ ] S1-T1.6 Fill in the access table: who owns Gmail, Railway, Google Cloud, Gemini and monday.com

**Done when:** Everyone can run Python and Git, has shown their Section 9 checkpoints, and every account has a named owner.

**Learn:** [Python tutorial](https://docs.python.org/3/tutorial/) · [Virtual environments](https://docs.python.org/3/tutorial/venv.html) · [Pro Git](https://git-scm.com/book/en/v2) · [Django tutorial](https://docs.djangoproject.com/en/stable/intro/tutorial01/)

#### S1-T2 Project skeleton and standards

*Lead dev · 10 h · after S1-T1*

Create the Django project and folder layout (Appendix B), with automatic formatting and a first test.

- [ ] S1-T2.1 Create the Django project and the pipeline/ package folders
- [ ] S1-T2.2 Read secrets from environment variables, never from code
- [ ] S1-T2.3 Add .env.example and document every variable (Appendix A)
- [ ] S1-T2.4 Add ruff and pre-commit so code is formatted automatically
- [ ] S1-T2.5 Add pytest with one passing test
- [ ] S1-T2.6 Write the 'run it locally' section of the README

**Done when:** A new teammate can clone the repo, follow the README, and run the app and one test in under 30 minutes.

**Learn:** [Django settings](https://docs.djangoproject.com/en/stable/topics/settings/) · [django-environ](https://django-environ.readthedocs.io/) · [Ruff](https://docs.astral.sh/ruff/) · [pre-commit](https://pre-commit.com/) · [pytest-django](https://pytest-django.readthedocs.io/)

#### S1-T3 Connect Django to the existing database

*Developer · 10 h · after S1-T2*

Point Django at the live Postgres without changing the 11 tables. Models marked managed = False never create or alter tables, which keeps migration 001 in charge of the schema.

- [ ] S1-T3.1 Create a local Postgres copy by running migration 001
- [ ] S1-T3.2 Set the connection to use the grants schema (search\_path)
- [ ] S1-T3.3 Generate models with inspectdb and mark each managed = False
- [ ] S1-T3.4 Read one row of each table in the Django shell
- [ ] S1-T3.5 Register read-only admin pages for all 11 tables
- [ ] S1-T3.6 Run migrate so only Django's own tables are created

**Done when:** Each of the 11 tables answers in the Django shell with no errors, and no table was altered.

**Learn:** [Legacy databases and inspectdb](https://docs.djangoproject.com/en/stable/howto/legacy-databases/) · [PostgreSQL schemas](https://www.postgresql.org/docs/current/ddl-schemas.html) · [Django and PostgreSQL](https://docs.djangoproject.com/en/stable/ref/databases/) · [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/)

#### S1-T4 Migration 002: fix the schema review findings

*Lead dev · 16 h · after S1-T3*

Apply the seven findings from the schema review (Q1 to Q7) and add the tables the pipeline needs. Migration 001 is live and is never edited. Write 002 as a plain numbered SQL file, test it on a copy first, and keep a way back.

- [ ] S1-T4.1 Q1 and Q2: make fit\_scores unique per opportunity, profile and rubric; add exclusion\_flags to opportunities
- [ ] S1-T4.2 Q3 and Q4: add ordinal to sightings; message\_id to eval\_field\_errors; LOI, geographies and eligibility to golden\_extractions; an opportunity\_dates table for multiple dates
- [ ] S1-T4.3 Q5, Q6 and Q7: updated\_at trigger; globally unique lower-case aliases; allow raw\_s3\_key to be empty with an upload\_status
- [ ] S1-T4.4 Add extraction\_runs, validation\_results and processing\_errors tables
- [ ] S1-T4.5 Test on the local copy
- [ ] S1-T4.6 Take a pg\_dump backup, then apply to production

**Done when:** 002 runs cleanly on a copy of production and then on production, and each of Q1 to Q7 has a passing check.

**Learn:** [PL/pgSQL triggers](https://www.postgresql.org/docs/current/plpgsql-trigger.html) · [Indexes on expressions](https://www.postgresql.org/docs/current/indexes-expressional.html) · [pg\_dump](https://www.postgresql.org/docs/current/app-pgdump.html)

#### S1-T5 Deploy to Railway

*Lead dev · 10 h · after S1-T3*

Get the app running on Railway with safe settings and a health check. Put every secret in Railway variables.

- [ ] S1-T5.1 Add a Dockerfile (or Railway build settings) and a gunicorn start command
- [ ] S1-T5.2 Serve static files with WhiteNoise
- [ ] S1-T5.3 Set variables in Railway, never in Git
- [ ] S1-T5.4 Set ALLOWED\_HOSTS and CSRF trusted origins
- [ ] S1-T5.5 Add /health that checks the database
- [ ] S1-T5.6 Run manage.py check --deploy and fix the warnings
- [ ] S1-T5.7 Create a staging environment that mirrors production

**Done when:** The team can log in at the staging and production addresses, and /health reports the database as reachable.

**Learn:** [Railway docs](https://docs.railway.com/) · [Railway variables](https://docs.railway.com/variables) · [Django deployment checklist](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/) · [Gunicorn](https://docs.gunicorn.org/en/stable/deploy.html) · [WhiteNoise](https://whitenoise.readthedocs.io/)

#### S1-T6 Users, roles and permissions

*Developer · 8 h · after S1-T5*

Give the team logins with the least access they need.

- [ ] S1-T6.1 Create groups: Admin, Grant Writer, Viewer
- [ ] S1-T6.2 Give each group only the permissions it needs
- [ ] S1-T6.3 Create named accounts; no shared logins
- [ ] S1-T6.4 Set a password policy and session timeout
- [ ] S1-T6.5 Test that a Viewer cannot edit or delete
- [ ] S1-T6.6 Decide on two-step login and record it in the decision log

**Done when:** Each role can do exactly what it should and nothing more, proven by a test per role.

**Learn:** [Django authentication and permissions](https://docs.djangoproject.com/en/stable/topics/auth/default/) · [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/)

#### S1-T7 Delivery tooling: CI and the monday.com board

*Developer · 10 h · after S1-T2*

Automatic checks on every change, and the sprint board the team will work from (Section 8.2).

- [ ] S1-T7.1 GitHub Action runs ruff and pytest on every pull request, against Postgres
- [ ] S1-T7.2 Turn on branch protection: one review before merge
- [ ] S1-T7.3 Add a pull request template with the Definition of Done
- [ ] S1-T7.4 Import the task spreadsheet into monday.com (first tab)
- [ ] S1-T7.5 Set up board statuses and automations
- [ ] S1-T7.6 Hold the first sprint planning on the board

**Done when:** A deliberately broken pull request fails CI, a good one passes, and the board holds all 41 tasks.

**Learn:** [GitHub Actions quickstart](https://docs.github.com/en/actions/quickstart) · [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow) · [monday.com: import from Excel](https://support.monday.com/hc/en-us/articles/360000219209-Import-files-from-Excel) · [monday.com support](https://support.monday.com/)

### Sprint 2: Capture (weeks 5 to 6)

**Goal:** Every GrantStation alert is stored once in the bucket and recorded in ingested\_messages, on a schedule, with a heartbeat. **Planned:** 72 h. **Demo:** Send a test alert and watch it appear in admin with a download link; pause the schedule and show the alarm.

#### S2-T1 Google Cloud and Gmail access

*Admin + Developer · 8 h · after S1-T1*

Create read-only API access to the one mailbox that receives GrantStation alerts. **Watch out:** an OAuth app left in Testing status has refresh tokens that expire after 7 days, which would silently stop capture. Use an Internal app if the organization uses Google Workspace, otherwise publish the app.

- [ ] S2-T1.1 Create a Google Cloud project and enable the Gmail API
- [ ] S2-T1.2 Configure the OAuth consent screen: Internal if the organization uses Google Workspace
- [ ] S2-T1.3 Otherwise publish the app, because tokens in Testing status expire after 7 days
- [ ] S2-T1.4 Request only the gmail.readonly scope
- [ ] S2-T1.5 Create a Desktop OAuth client and run the quickstart locally
- [ ] S2-T1.6 Save the refresh token in Railway variables, never in Git
- [ ] S2-T1.7 Create a Gmail filter that labels GrantStation alerts with a GrantStation label

**Done when:** A script prints the subject lines of the last 5 labelled emails on a laptop, and the production service does the same using only environment variables.

**Learn:** [Gmail API Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python) · [Google OAuth 2.0 overview](https://developers.google.com/identity/protocols/oauth2) · [Gmail filters](https://support.google.com/mail/answer/6579) · [Railway variables](https://docs.railway.com/variables)

#### S2-T2 Gmail client

*Developer · 12 h · after S2-T1*

A small module that lists and downloads alert emails safely.

- [ ] S2-T2.1 Build gmail\_client.py: list messages with the GrantStation label, with pagination
- [ ] S2-T2.2 Fetch each message in raw format and decode it
- [ ] S2-T2.3 Retry on rate limits and temporary errors
- [ ] S2-T2.4 Return the raw bytes plus the Gmail message and thread IDs
- [ ] S2-T2.5 Add a fake Gmail client for tests
- [ ] S2-T2.6 Write tests for pagination and retries

**Done when:** In tests the client returns every labelled message exactly once across two pages and survives a simulated rate-limit error.

**Learn:** [Gmail API users.messages.get](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) · [tenacity](https://tenacity.readthedocs.io/) · [pytest](https://docs.pytest.org/en/stable/getting-started.html)

#### S2-T3 Raw email storage in the bucket

*Developer · 10 h · after S1-T5*

Store every email exactly as it arrived. Railway buckets are private and S3-compatible but have no automatic backups, so the backup plan is part of this task.

- [ ] S2-T3.1 Create the bucket in Railway and connect its credentials to the service
- [ ] S2-T3.2 Write storage.py with boto3: put, get, exists and a presigned download link
- [ ] S2-T3.3 Use keys like emails/2026/10/\<gmail\_id>.eml
- [ ] S2-T3.4 Verify each upload by reading back its size or checksum
- [ ] S2-T3.5 Test with moto (a fake S3)
- [ ] S2-T3.6 Write the backup plan: a weekly copy to a second location

**Done when:** A test uploads and downloads a file, and a real upload to the staging bucket appears under the expected key.

**Learn:** [Railway storage buckets](https://docs.railway.com/storage-buckets) · [boto3 S3 reference](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html) · [moto](https://docs.getmoto.org/en/latest/)

#### S2-T4 Email parser and 25 real samples

*Developer · 12 h · after S2-T2*

Turn a raw email into clean, labelled text and fields.

- [ ] S2-T4.1 Ask the grant team for 25 real alert emails across all alert types
- [ ] S2-T4.2 Remove personal data and save them as test fixtures
- [ ] S2-T4.3 Parse headers, plain text and HTML with Python's email module
- [ ] S2-T4.4 Convert HTML to clean text, keeping links with their anchor text
- [ ] S2-T4.5 Detect alert\_type from sender and subject
- [ ] S2-T4.6 Remove footers and unsubscribe links
- [ ] S2-T4.7 Write one test per fixture

**Done when:** All 25 fixtures parse to the expected sender, subject, date, text and alert\_type, with no tracking footers left.

**Learn:** [Python email examples](https://docs.python.org/3/library/email.examples.html) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) · [pytest parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html)

#### S2-T5 Ingest orchestration with idempotency

*Lead dev · 14 h · after S2-T2, S2-T3, S2-T4*

One flow that downloads, stores, parses and records an email, and is safe to run twice.

- [ ] S2-T5.1 Write ingest\_message.py: download, upload, parse and insert as one flow
- [ ] S2-T5.2 Skip messages whose gmail\_message\_id already exists
- [ ] S2-T5.3 Record failures in processing\_errors instead of failing silently
- [ ] S2-T5.4 Save attachments to the bucket if any exist; skip unsupported types
- [ ] S2-T5.5 Add manage.py fetch\_alerts with --dry-run and --limit
- [ ] S2-T5.6 Test: run twice and expect zero duplicates

**Done when:** Running the command twice on the same inbox creates no duplicate rows or files, and a forced failure shows up in processing\_errors.

**Learn:** [Custom management commands](https://docs.djangoproject.com/en/stable/howto/custom-management-commands/) · [Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/) · [Python logging how-to](https://docs.python.org/3/howto/logging.html)

#### S2-T6 Schedule and heartbeat

*Developer · 10 h · after S2-T5*

Run the fetch automatically and raise an alarm if alerts stop arriving. **Watch out:** Railway cron uses UTC, runs no more often than every 5 minutes, and skips the next run if the job has not exited.

- [ ] S2-T6.1 Create a Railway cron service that runs fetch\_alerts every 15 minutes
- [ ] S2-T6.2 Make the job exit when finished, or Railway skips the next run
- [ ] S2-T6.3 Remember cron times are in UTC
- [ ] S2-T6.4 Add a daily heartbeat check: alarm if no alerts arrived in 48 hours
- [ ] S2-T6.5 Send the alarm to the grant team (email or monday notification)
- [ ] S2-T6.6 Add Sentry (or similar) for error alerts
- [ ] S2-T6.7 Write the 'alerts stopped' runbook entry

**Done when:** The cron runs on schedule in staging, and a simulated 48-hour silence triggers the alarm.

**Learn:** [Railway cron jobs](https://docs.railway.com/reference/cron-jobs) · [Healthchecks.io](https://healthchecks.io/docs/) · [Sentry for Django](https://docs.sentry.io/platforms/python/integrations/django/)

#### S2-T7 Admin screens for messages and errors

*Developer · 6 h · after S2-T5*

Let the team see what was captured and what failed.

- [ ] S2-T7.1 Message list with filters (status, alert\_type, date) and search
- [ ] S2-T7.2 Download link for the raw email via a presigned URL
- [ ] S2-T7.3 Errors list with a resolved action
- [ ] S2-T7.4 Show counts on the admin home page
- [ ] S2-T7.5 Show the parsed text next to the raw email

**Done when:** The grant team can find any alert by sender or date, download the original, and see failed items.

**Learn:** [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/) · [boto3 S3 reference](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html)

### Sprint 3: Understand (weeks 7 to 8)

**Goal:** Each stored email becomes validated sightings from Gemini, with every model call logged. **Planned:** 74 h. **Demo:** Process a real alert; show sightings with evidence quotes and one result held in quarantine.

#### S3-T1 Text preparation

*Developer · 8 h · after S2-T5*

Build the exact text the model will read, with every part labelled so evidence can be traced.

- [ ] S3-T1.1 Build labelled text blocks (email section, links) from the parsed email
- [ ] S3-T1.2 Keep a stable order and clear separators
- [ ] S3-T1.3 Split very long emails into parts
- [ ] S3-T1.4 Save the exact text sent to the model
- [ ] S3-T1.5 Ask the grant team whether any alert includes PDFs
- [ ] S3-T1.6 Only if yes: add pdf\_extractor.py (check the PyMuPDF licence; pypdf is an alternative)
- [ ] S3-T1.7 Write tests

**Done when:** For any stored email, one command prints the exact labelled text that will be sent to the model.

**Learn:** [Python email examples](https://docs.python.org/3/library/email.examples.html) · [pytest](https://docs.pytest.org/en/stable/getting-started.html) · [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/)

#### S3-T2 Extraction schema in Pydantic

*Developer · 10 h · after S1-T4*

Define exactly what a valid model answer looks like, so bad answers are caught by code.

- [ ] S3-T2.1 Write the Pydantic models for one grant and for the email result
- [ ] S3-T2.2 Use enums that match the table checks (deadline\_type and others)
- [ ] S3-T2.3 Use GrantStation's exact labels for focus areas and support types
- [ ] S3-T2.4 Add evidence-quote fields and missing\_fields
- [ ] S3-T2.5 Export the JSON Schema
- [ ] S3-T2.6 Test with 5 good and 5 bad examples

**Done when:** Valid examples pass, invalid ones fail with clear messages, and the schema is ready to hand to Gemini.

**Learn:** [Pydantic](https://docs.pydantic.dev/latest/) · [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)

#### S3-T3 Prompt v1 and the LLM client

*Lead dev · 16 h · after S3-T2*

Call Gemini safely, behind an interface that lets the provider change later. Set temperature to 0, pin the exact model version, and treat email text as untrusted data that can contain hostile instructions.

- [ ] S3-T3.1 Save the extraction prompt as prompts/extract\_v1.md with a version number
- [ ] S3-T3.2 Create an LLMClient interface so the provider can change
- [ ] S3-T3.3 Implement the Gemini client with structured output and temperature 0
- [ ] S3-T3.4 Add an OpenAI client as the fallback and leave a slot for Claude
- [ ] S3-T3.5 Add timeouts, retries and a daily cost cap
- [ ] S3-T3.6 Log tokens, cost and model version for every call
- [ ] S3-T3.7 Confirm the Gemini terms: use a paid tier so content is not used for training
- [ ] S3-T3.8 Test prompt injection with 3 hostile sample emails

**Done when:** A real alert returns valid structured JSON through the interface, the call is logged with its cost, and hostile emails neither change the output format nor trigger anything else.

**Learn:** [Gemini quickstart](https://ai.google.dev/gemini-api/docs/quickstart) · [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [OpenAI structured outputs](https://platform.openai.com/docs/guides/structured-outputs) · [Gemini API terms](https://ai.google.dev/gemini-api/terms) · [OWASP: prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [tenacity](https://tenacity.readthedocs.io/)

#### S3-T4 Extraction orchestration

*Lead dev · 12 h · after S3-T1, S3-T3*

One flow that turns a stored email into saved sightings.

- [ ] S3-T4.1 Write process\_message.py: load, build text, call model, validate, save
- [ ] S3-T4.2 Save an extraction\_runs row before and after each call
- [ ] S3-T4.3 Create sightings with ordinal numbers
- [ ] S3-T4.4 Mark the message parsed or failed
- [ ] S3-T4.5 Add manage.py process\_messages with --limit and --message-id
- [ ] S3-T4.6 Make reruns safe: a rerun replaces, never duplicates
- [ ] S3-T4.7 Test with a fake LLM client

**Done when:** process\_messages on 10 real emails creates sightings with no duplicates on a rerun, and failures land in processing\_errors.

**Learn:** [Custom management commands](https://docs.djangoproject.com/en/stable/howto/custom-management-commands/) · [Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/) · [pytest](https://docs.pytest.org/en/stable/getting-started.html)

#### S3-T5 Validation layer v1

*Developer + Lead dev · 14 h · after S3-T2*

Code that checks the model's answer, because the model must never check itself. The deadline check is the most important rule in the project.

- [ ] S3-T5.1 Structural checks: valid JSON, schema, no extra fields
- [ ] S3-T5.2 Field checks: valid dates, non-negative amounts, well-formed URLs
- [ ] S3-T5.3 Cross-field checks: min <= max, a fixed deadline needs a date
- [ ] S3-T5.4 Grounding check: every evidence quote appears in the email text
- [ ] S3-T5.5 Recompute the deadline from deadline\_raw with dateparser and compare
- [ ] S3-T5.6 Outcomes: pass, pass with warnings, quarantine
- [ ] S3-T5.7 Retry once with the error fed back, then quarantine
- [ ] S3-T5.8 Save results to validation\_results
- [ ] S3-T5.9 Write table-driven tests for every rule

**Done when:** Every rule has at least one passing and one failing test, and a deliberately wrong deadline is caught.

**Learn:** [dateparser](https://dateparser.readthedocs.io/) · [pytest parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html) · [Pydantic](https://docs.pydantic.dev/latest/)

#### S3-T6 Link resolution

*Developer · 6 h · after S3-T4*

Find each grant's real link so duplicates can be detected.

- [ ] S3-T6.1 Confirm GrantStation allows following links (decision D7)
- [ ] S3-T6.2 Follow redirects with a timeout and an allowlist
- [ ] S3-T6.3 Store canonical\_link and the sha256 link\_hash
- [ ] S3-T6.4 Do not scrape page content in the MVP
- [ ] S3-T6.5 Handle dead links without failing the message
- [ ] S3-T6.6 Test with redirect fixtures

**Done when:** Tracking links resolve to canonical links with a stored hash, and dead or slow links are handled gracefully.

**Learn:** [HTTPX](https://www.python-httpx.org/) · [Python hashlib](https://docs.python.org/3/library/hashlib.html)

#### S3-T7 Admin review screens for extraction

*Developer · 8 h · after S3-T4, S3-T5*

Let a person check what the model produced.

- [ ] S3-T7.1 Sightings list with source text and evidence side by side
- [ ] S3-T7.2 Show validation results and warnings inline
- [ ] S3-T7.3 Filters: quarantined, low confidence
- [ ] S3-T7.4 Action: mark verified or send for re-run
- [ ] S3-T7.5 Show prompt version, model and cost per run

**Done when:** A reviewer can see the source and the result side by side and send a bad result back for re-run in under a minute.

**Learn:** [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/)

### Sprint 4: Trust (weeks 9 to 10)

**Goal:** Accuracy is measured against labelled emails, and sightings merge into single opportunities with matched funders. **Planned:** 78 h. **Demo:** Run the evaluation and show per-field accuracy; show one grant merged from three emails. **Needs the grant writer** for about 6 hours a week.

#### S4-T1 Labelled test set (golden set)

*Grant writer + Developer · 16 h · after S3-T4*

Build the answer key that accuracy is measured against. Label only what the email says, not what you know about the funder, so the test matches what the model can see.

- [ ] S4-T1.1 Choose 25 emails covering every alert type and edge case (multi-grant, no deadline, rolling)
- [ ] S4-T1.2 Write a one-page labelling guide so everyone labels the same way
- [ ] S4-T1.3 Label each grant (ordinal, funder, title, link, dates, amounts, labels) in a sheet
- [ ] S4-T1.4 Double-label 5 emails and compare to check agreement
- [ ] S4-T1.5 Import labels into golden\_messages and golden\_extractions
- [ ] S4-T1.6 Lock the set: no edits without a version note

**Done when:** The golden set holds 25 labelled emails, 5 of them double-labelled with agreement the team accepts, and the set is locked.

**Learn:** [Your AI product needs evals](https://hamel.dev/blog/posts/evals/)

#### S4-T2 Evaluation harness

*Lead dev · 16 h · after S4-T1*

A command that scores the model against the answer key. Missing a grant entirely (recall) is scored separately from getting its fields wrong.

- [ ] S4-T2.1 Match extracted grants to labelled grants (ordinal first, then fuzzy title)
- [ ] S4-T2.2 Normalize funder names, amounts and dates before comparing
- [ ] S4-T2.3 Compute recall, precision and per-field accuracy
- [ ] S4-T2.4 Count null-correctness: null when absent, value when present
- [ ] S4-T2.5 Write eval\_runs and eval\_field\_errors
- [ ] S4-T2.6 Add manage.py run\_eval with --prompt-version
- [ ] S4-T2.7 Export an HTML or CSV report

**Done when:** run\_eval produces a report with recall, precision and per-field accuracy, and lists every error with its kind.

**Learn:** [RapidFuzz](https://rapidfuzz.github.io/RapidFuzz/) · [Accuracy, precision and recall](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall) · [pytest](https://docs.pytest.org/en/stable/getting-started.html)

#### S4-T3 Prompt improvement cycle

*Developer + Lead dev · 12 h · after S4-T2*

Improve the prompt using evidence, one change at a time.

- [ ] S4-T3.1 Run the evaluation and group errors by kind
- [ ] S4-T3.2 Change one thing at a time (v2, v3)
- [ ] S4-T3.3 Re-run and record results in the changelog
- [ ] S4-T3.4 Set the release gate: deadline and amount accuracy must not drop
- [ ] S4-T3.5 Set the goal: grant detection recall of 1.00 on the golden set
- [ ] S4-T3.6 Freeze the winning prompt and record its version

**Done when:** The frozen prompt beats v1 on the report, meets the release gate, and the changelog explains every change.

**Learn:** [Gemini prompting strategies](https://ai.google.dev/gemini-api/docs/prompting-strategies) · [Your AI product needs evals](https://hamel.dev/blog/posts/evals/)

#### S4-T4 Funders and aliases

*Developer · 12 h · after S3-T7*

Recognize the same funder under different names.

- [ ] S4-T4.1 Normalize names (case, punctuation, The, Inc.)
- [ ] S4-T4.2 Match in order: EIN, exact alias, trigram similarity
- [ ] S4-T4.3 Enable pg\_trgm and add the index in a migration
- [ ] S4-T4.4 Create a new funder when no match is found
- [ ] S4-T4.5 Send low-confidence matches to a review list
- [ ] S4-T4.6 Admin screen to confirm or split aliases
- [ ] S4-T4.7 Look up EINs by hand with ProPublica Nonprofit Explorer

**Done when:** Variants of the same funder resolve to one funders row, and uncertain matches wait in a review list.

**Learn:** [pg\_trgm](https://www.postgresql.org/docs/current/pgtrgm.html) · [ProPublica Nonprofit Explorer](https://projects.propublica.org/nonprofits/) · [RapidFuzz](https://rapidfuzz.github.io/RapidFuzz/)

#### S4-T5 Merge sightings into opportunities

*Lead dev · 14 h · after S4-T4*

Turn many sightings of the same grant into one opportunity.

- [ ] S4-T5.1 Match by link\_hash first, then by funder, title and date similarity
- [ ] S4-T5.2 Record match\_method and match\_confidence
- [ ] S4-T5.3 Create opportunity\_dates from the sighting's dates
- [ ] S4-T5.4 Flag conflicting deadlines for review instead of overwriting
- [ ] S4-T5.5 Set enrichment\_state to email\_only
- [ ] S4-T5.6 Test: one grant seen in three emails becomes one opportunity
- [ ] S4-T5.7 Make the job idempotent

**Done when:** One grant seen in three emails is one opportunity with three sightings, and a rerun changes nothing.

**Learn:** [pg\_trgm](https://www.postgresql.org/docs/current/pgtrgm.html) · [Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/)

#### S4-T6 Opportunity screens

*Developer · 8 h · after S4-T5*

Give the team a clear view of every opportunity.

- [ ] S4-T6.1 Opportunity list with filters (status, deadline, funder)
- [ ] S4-T6.2 Detail page with sightings, dates and evidence inline
- [ ] S4-T6.3 CSV export
- [ ] S4-T6.4 Show days until deadline and highlight under 31 days

**Done when:** The grant team can filter to grants due soon and open any grant to see where each fact came from.

**Learn:** [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/)

### Sprint 5: Decide (weeks 11 to 12)

**Goal:** Opportunities are gated and scored; the grant team works from a ranked list in admin and monday.com. **Planned:** 80 h. **Demo:** Show the ranked list, mark one Pursue, see the monday item appear, send the weekly digest. **Needs the grant writer and product owner** for S5-T1 and S5-T7.

#### S5-T1 Finalize the match profile (version 2)

*Product owner + Grant writer · 8 h · after S4-T6*

Settle what a fit means, in writing, before building the gate. Never edit version 1; add version 2 so old scores stay explainable.

- [ ] S5-T1.1 Review the conflicts with the organization's guidelines (Section 4)
- [ ] S5-T1.2 Add Maryland (Baltimore) and the literacy and books focus area, or record why not
- [ ] S5-T1.3 Decide the lead time (31 days versus the 2-to-4-month window)
- [ ] S5-T1.4 Define 'outside network' and '$1M budget+'
- [ ] S5-T1.5 Set min\_award
- [ ] S5-T1.6 Insert match\_profile v2 as active
- [ ] S5-T1.7 Get written sign-off from the grant team

**Done when:** Version 2 is active, every conflict in Section 4 has a recorded decision, and the grant team has signed off in writing.

**Learn:** [Architecture decision records](https://adr.github.io/)

#### S5-T2 Eligibility gate

*Lead dev · 12 h · after S5-T1*

Pass, fail or unclear for each rule, with the reason. Plain code handles the rules that are facts (state, support type, lead days); the model handles only judgment rules (adults only, pet adoption). 'Unclear' goes to a person and is never auto-rejected.

- [ ] S5-T2.1 Code the rules for states, support types, lead days and exclusions
- [ ] S5-T2.2 Ask the model only for judgment rules (adults-only, pet adoption)
- [ ] S5-T2.3 Return pass, fail or unclear for each rule
- [ ] S5-T2.4 Write failed\_criteria; unclear goes to human review
- [ ] S5-T2.5 Unit-test every rule with edge cases
- [ ] S5-T2.6 Log every decision with its reason

**Done when:** Every opportunity has a gate result with reasons, and a deliberately ineligible example is rejected for the right reason.

**Learn:** [Pydantic](https://docs.pydantic.dev/latest/) · [pytest parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html)

#### S5-T3 Fit scoring

*Lead dev · 14 h · after S5-T2*

Score each eligible grant 0 to 100, shown as 0 to 10, with reasons. The model rates each component; code adds them up, so the arithmetic is never the model's job.

- [ ] S5-T3.1 Save the scoring prompt as prompts/score\_v1.md
- [ ] S5-T3.2 Define the Pydantic score schema (components with reasons)
- [ ] S5-T3.3 Calculate the total in code from component ratings and weights
- [ ] S5-T3.4 Write fit\_scores with rubric\_version, model and prompt version
- [ ] S5-T3.5 Add score validation checks (range, arithmetic, reasons cite fields)
- [ ] S5-T3.6 Rescoring adds a new row and marks the old one not current
- [ ] S5-T3.7 Show the display score 0 to 10

**Done when:** Eligible grants have a stored score with component reasons, the total matches the arithmetic, and a rescore keeps the history.

**Learn:** [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [Gemini prompting strategies](https://ai.google.dev/gemini-api/docs/prompting-strategies)

#### S5-T4 Ranked list and the pursue decision

*Developer · 14 h · after S5-T3*

The screen where the grant writer decides what to pursue.

- [ ] S5-T4.1 Ranked screen sorted by score with the gate result
- [ ] S5-T4.2 Filters: eligible only, deadline within N days
- [ ] S5-T4.3 Actions: Pursue, Pass (with a reason), Needs info
- [ ] S5-T4.4 Limit these actions to the Grant Writer group
- [ ] S5-T4.5 Add a Select N action that marks the top N for drafting
- [ ] S5-T4.6 Log who decided and when

**Done when:** A grant writer can pursue, pass or request info from the ranked list, and a Viewer cannot.

**Learn:** [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/) · [Django authentication and permissions](https://docs.djangoproject.com/en/stable/topics/auth/default/)

#### S5-T5 monday.com sync

*Developer · 14 h · after S5-T4*

Mirror eligible opportunities onto a board the grant team already works in. Store each monday item ID so reruns update items instead of creating duplicates. Zapier is optional here: it only earns its place if the team wants no-code rules the monday automations cannot express.

- [ ] S5-T5.1 Create the grant-team board and columns in monday.com
- [ ] S5-T5.2 Store the monday token in Railway variables
- [ ] S5-T5.3 Write a small client for the monday GraphQL API
- [ ] S5-T5.4 Create or update one item per eligible opportunity, storing the item ID
- [ ] S5-T5.5 Map statuses: Pursue in the app becomes Pursuing in monday
- [ ] S5-T5.6 Add automations: notify the writer on new items, remind before deadlines
- [ ] S5-T5.7 Decide whether Zapier adds anything (optional)

**Done when:** Marking a grant Pursue creates exactly one item on the monday board, and a rerun updates it instead of duplicating.

**Learn:** [monday.com API reference](https://developer.monday.com/api-reference/docs) · [monday.com support](https://support.monday.com/) · [Zapier help](https://help.zapier.com/)

#### S5-T6 Notifications and weekly digest

*Developer · 8 h · after S5-T4*

A weekly email so nothing relies on someone remembering to look.

- [ ] S5-T6.1 Choose an email provider for sending (not the read-only Gmail login)
- [ ] S5-T6.2 Build a weekly digest: top eligible grants with deadlines
- [ ] S5-T6.3 Alert when a high-score grant has under 31 days left
- [ ] S5-T6.4 Link each grant to its admin page
- [ ] S5-T6.5 Send test digests to the grant writer first

**Done when:** The writer receives a correct weekly digest, and an urgent grant triggers a timely alert.

**Learn:** [Sending email in Django](https://docs.djangoproject.com/en/stable/topics/email/)

#### S5-T7 Scoring check against the team's decisions

*Grant writer + Developer · 10 h · after S5-T3*

Check that the machine agrees with the people who know the work.

- [ ] S5-T7.1 Collect 15 to 20 past alerts the team already judged
- [ ] S5-T7.2 Score them and compare with the team's decisions
- [ ] S5-T7.3 Count agreement and list the disagreements
- [ ] S5-T7.4 Adjust weights or rules in a new rubric version
- [ ] S5-T7.5 Record the agreement rate as the baseline

**Done when:** The team has a recorded agreement rate and a list of disagreements, and any rule changes are in a new rubric version.

**Learn:** [Accuracy, precision and recall](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall) · [Your AI product needs evals](https://hamel.dev/blog/posts/evals/)

### Sprint 6: Ship (weeks 13 to 14)

**Goal:** First drafts for selected grants, reviewed by the writer, with security hardening and launch. **Planned:** 78 h. **Demo:** End to end from alert to approved draft; runbook fire drill; go-live checklist signed. If Sprints 1 to 5 slipped, apply decision D6 and drop S6-T1 to S6-T3.

#### S6-T1 Source library and migration 003

*Lead dev · 8 h · after S5-T4*

Store the approved organization materials that drafts may use. Drafts can only be as accurate as these.

- [ ] S6-T1.1 Migration 003: source\_documents, applications, review\_events
- [ ] S6-T1.2 Load the approved organization profile as source S1
- [ ] S6-T1.3 Record version, owner and review date for each source
- [ ] S6-T1.4 Admin screen to add and retire sources
- [ ] S6-T1.5 Never load board member data
- [ ] S6-T1.6 Test the constraints

**Done when:** Migration 003 is applied, and the approved profile is stored as source S1 with its version and review date.

**Learn:** [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/) · [PostgreSQL tutorial](https://www.postgresql.org/docs/current/tutorial.html)

#### S6-T2 Draft generator

*Lead dev · 16 h · after S6-T1*

Generate a first draft that uses only approved sources and flags every gap. Placeholders such as \[WRITER INPUT NEEDED\] are a feature: a visible gap is safer than an invented fact.

- [ ] S6-T2.1 Save the drafting prompt as prompts/draft\_v1.md
- [ ] S6-T2.2 Pydantic schema: sections, claims with source ID and supporting quote, unverified flags
- [ ] S6-T2.3 Generate only for grants marked selected
- [ ] S6-T2.4 Check every supporting quote appears in its source
- [ ] S6-T2.5 Check every number and date in the draft appears in the sources
- [ ] S6-T2.6 Block drafts that contain unfilled template markers
- [ ] S6-T2.7 Store drafts in applications with source versions
- [ ] S6-T2.8 Test with a hostile source document

**Done when:** A draft cites a source for every claim, unsupported claims are flagged, and a hostile document cannot make the model invent facts.

**Learn:** [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [OWASP: prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

#### S6-T3 Writer review workflow

*Developer · 10 h · after S6-T2*

Let the writer review, edit, approve and export. The writer submits to the funder by hand.

- [ ] S6-T3.1 Show the draft with highlighted \[S#\], \[UNVERIFIED\] and \[WRITER INPUT NEEDED\] tags
- [ ] S6-T3.2 Status flow: drafted, in review, changes requested, approved, submitted
- [ ] S6-T3.3 Log each action in review\_events
- [ ] S6-T3.4 Export a clean .docx (tags stripped) with python-docx
- [ ] S6-T3.5 Record the final outcome (awarded, declined) when known

**Done when:** The writer can take a draft from drafted to approved, every step is logged, and the exported Word file has no internal tags.

**Learn:** [python-docx](https://python-docx.readthedocs.io/) · [Django admin](https://docs.djangoproject.com/en/stable/ref/contrib/admin/)

#### S6-T4 Security and privacy hardening

*Lead dev + Admin · 12 h · after S6-T3*

Close the gaps before real use.

- [ ] S6-T4.1 Run manage.py check --deploy and fix findings
- [ ] S6-T4.2 Run pip-audit on dependencies
- [ ] S6-T4.3 Rotate every secret and confirm none is in Git history
- [ ] S6-T4.4 Confirm the Gmail scope is read-only and Gemini is on the paid tier
- [ ] S6-T4.5 Review logs for personal data
- [ ] S6-T4.6 Rate-limit logins
- [ ] S6-T4.7 Test prompt injection with 5 hostile emails and 3 hostile documents

**Done when:** Every item in the security checklist (Section 11) is ticked, and no secret appears in the code or its history.

**Learn:** [Django deployment checklist](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/) · [pip-audit](https://pypi.org/project/pip-audit/) · [OWASP: prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

#### S6-T5 Reliability, backups and the runbook

*Lead dev · 10 h · after S6-T4*

Make failures visible, recoverable and boring.

- [ ] S6-T5.1 Daily database backup and a tested restore
- [ ] S6-T5.2 Weekly copy of the bucket to a second location
- [ ] S6-T5.3 Add the kill switch: PIPELINE\_ENABLED=false stops all processing
- [ ] S6-T5.4 Write runbook entries: alerts stopped, token expired, Gemini down, quarantine growing, bad migration
- [ ] S6-T5.5 Run a fire drill with a beginner following only the runbook

**Done when:** A beginner restores a backup and handles a simulated outage using only the runbook, and the kill switch stops processing within one run.

**Learn:** [pg\_dump](https://www.postgresql.org/docs/current/app-pgdump.html) · [Railway storage buckets](https://docs.railway.com/storage-buckets) · [Healthchecks.io](https://healthchecks.io/docs/)

#### S6-T6 User acceptance testing and training

*Grant writer + Product owner · 10 h · after S6-T3, S5-T5*

Prove the grant team can do their real work with it.

- [ ] S6-T6.1 Write 10 test scenarios in plain language
- [ ] S6-T6.2 The grant team runs them on staging
- [ ] S6-T6.3 Log defects on the board and fix the blockers
- [ ] S6-T6.4 Hold a 1-hour training session
- [ ] S6-T6.5 Give out a one-page user guide
- [ ] S6-T6.6 Collect feedback and agree the go/no-go

**Done when:** All 10 scenarios pass or have an accepted workaround, and the grant team signs a go/no-go.

**Learn:** [The Scrum Guide](https://scrumguides.org/scrum-guide.html)

#### S6-T7 Launch, hypercare and documentation

*All · 12 h · after S6-T4, S6-T5, S6-T6*

Go live, watch closely for two weeks, and leave good documentation behind.

- [ ] S6-T7.1 Complete the go-live checklist (Section 11)
- [ ] S6-T7.2 Switch the production cron on
- [ ] S6-T7.3 Check errors and quarantine daily for two weeks
- [ ] S6-T7.4 Report results against the success measures
- [ ] S6-T7.5 Update the README, architecture notes and decision log
- [ ] S6-T7.6 Hold the retrospective and write the Phase Two backlog (calendar, enrichment, learning loop)

**Done when:** The system is live, the first two weeks are monitored, results are reported against the success measures, and Phase Two has a backlog.

**Learn:** [Architecture decision records](https://adr.github.io/) · [The Scrum Guide](https://scrumguides.org/scrum-guide.html)

## 11. Checklists and runbook starters

### 11.1 Testing strategy

| Layer | What it checks | Tools | When it runs |
| --- | --- | --- | --- |
| Unit | Parsers, validators, scoring arithmetic, one rule at a time | pytest with fixtures | Every pull request |
| Integration | Database, bucket, Gmail and AI calls through fakes | pytest-django, moto, fake clients | Every pull request |
| Evaluation | Extraction accuracy against the golden set | run\_eval | After any prompt or model change; release gate |
| Security | Hostile emails and documents, permissions | pytest plus manual | S3-T3, S6-T4 |
| User acceptance | The grant team's real tasks on staging | Test scenarios | S6-T6 |

**Rule:** automated tests never call the real Gemini, Gmail or monday.com. Only evaluation runs call the model.

### 11.2 Security checklist

- [ ] Gmail access is read-only, and the OAuth app is Internal or published (no 7-day tokens)
- [ ] Secrets live only in Railway variables, are not in Git history, and have been rotated
- [ ] Staging and production use different credentials
- [ ] Gemini is on a paid tier whose terms were read and recorded
- [ ] Board member information is never loaded or sent anywhere
- [ ] Named accounts, groups with least access, password policy, login rate limit
- [ ] Bucket stays private; download links are short-lived presigned URLs
- [ ] Email and document text is treated as data; model calls have no tools or actions
- [ ] Logs and error reports contain no personal data
- [ ] Dependencies checked with pip-audit

### 11.3 Go-live checklist

- [ ] Every task in Sprints 1 to 6 is Done, or consciously deferred and written in the decision log
- [ ] Migrations 002 and 003 are applied on production after a backup
- [ ] Production cron is on; the heartbeat has been tested; the alarm recipient is confirmed
- [ ] The Gmail token cannot expire (calendar reminder set if anything is time-limited)
- [ ] Golden-set and agreement results meet the targets in Section 2
- [ ] Training done; the one-page guide is shared
- [ ] Runbook fire drill done; kill switch tested
- [ ] Sponsor and grant team have signed the go/no-go

### 11.4 Runbook starters

| Symptom | Likely cause | First action |
| --- | --- | --- |
| No new alerts for 48 hours | Gmail token expired, label filter changed, or cron stopped | Check cron logs; test the Gmail login; check the label filter |
| Quarantine list growing | Email format changed or a prompt regression | Open a sample; run run\_eval; roll back the prompt version |
| Gemini errors or timeouts | Outage, quota or key problem | Check quota; switch LLM\_PROVIDER to the fallback; emails stay safely stored meanwhile |
| Duplicate opportunities | Link hash changed or matching too strict | Check match\_method on the sightings; merge by hand |
| Cost spike | A loop or unusually large emails | Check the daily cap; group extraction\_runs by day |
| Bad migration | Untested change | Stop the cron with PIPELINE\_ENABLED=false; restore from the backup |

## 12. Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
| --- | --- | --- | --- | --- | --- |
| R1 | Beginner team gets stuck or slips | High | High | Sprint 0, one-hour rule, mentor or outside reviewer, light Sprint 1, re-plan after Sprint 1 | Tech lead |
| R2 | A wrong deadline reaches the team | Medium | High | Deadline recomputed in code; evidence shown beside each value; human review | Lead dev |
| R3 | A draft contains an invented claim | Medium | High | Source-only drafts, quote and number checks, visible flags; the writer verifies | Lead dev |
| R4 | Alerts are missed silently | Medium | High | Heartbeat, error queue, weekly spot check against the GrantStation site | Developer |
| R5 | Gmail token expires | High if misconfigured | High | Internal or published OAuth app; heartbeat; calendar reminder | Account admin |
| R6 | Raw emails lost (buckets have no automatic backups) | Low | High | Weekly copy to a second location; parsed text also lives in Postgres | Account admin |
| R7 | Alert format changes | Medium | Medium | Fixtures, quarantine, evaluation after changes | Developer |
| R8 | AI provider outage, price or terms change | Medium | Medium | LLMClient interface, fallback provider, daily cost cap | Tech lead |
| R9 | Sensitive data sent to a model | Low | High | Paid tier, no board data, log review | Product owner |
| R10 | GrantStation terms limit automation or link following | Medium | Medium | Read the terms (D7); store links only if unclear | Product owner |
| R11 | Scope creep | High | Medium | Phase Two list; product owner is gatekeeper; decision log | Product owner |
| R12 | Knowledge sits with one person | Medium | Medium | Pairing, documentation, runbook fire drill | Tech lead |
| R13 | A bad migration damages the live database | Low | High | Test on a copy; pg\_dump first; never edit 001 | Lead dev |
| R14 | Cron silently skips runs | Medium | Medium | Jobs exit when done; short jobs; heartbeat | Developer |
| R15 | Grant team has no time for labelling or testing | Medium | High | Book the hours in advance; sponsor protects them | Product owner |

## 13. Costs to budget

No prices are quoted here because they change. Confirm current pricing before approval.

- Railway: app service, cron service, PostgreSQL, bucket, and the staging environment
- Gemini API usage on a paid tier; OpenAI usage if the fallback is used; a daily cap is built in (S3-T3)
- monday.com seats for the build team and the grant team
- A transactional email provider for the weekly digest
- Sentry and Healthchecks (free tiers may be enough)
- Mentor or outside reviewer time
- Team time: **454 planned hours** across Sprints 1 to 6, plus about 30 to 35 hours of learning per beginner in Sprint 0

## 14. Glossary

| Term | Meaning |
| --- | --- |
| Alert | One email from GrantStation, often listing several grants |
| Sighting | One grant seen in one email |
| Opportunity | The merged, single record for a grant seen in one or more emails |
| Funder and alias | A real funder, and the other spellings of its name |
| Golden set | Emails a person has labelled, used as the answer key |
| Recall and precision | Recall: how many real grants were found. Precision: how many returned items were real |
| Idempotent | Safe to run twice: the second run changes nothing |
| Migration | A numbered, versioned change to the database structure |
| Management command | A Django command you run, such as manage.py fetch\_alerts |
| Cron | A schedule that starts a job at set times |
| Bucket and presigned URL | S3-style file storage, and a temporary download link for one file |
| Prompt injection | Hostile instructions hidden in text that the model reads |
| Quarantine | A result held for a person to check instead of being used |
| Gate and rubric | Gate: pass or fail eligibility rules. Rubric: the scoring criteria and weights |
| Pydantic | A Python library that defines and checks the shape of data |
| CI | Automatic checks that run on every pull request |
| Staging | A safe copy of production for testing |

## Appendix A: Environment variables (names only, never values in Git)

| Name | Used by | Notes |
| --- | --- | --- |
| DJANGO\_SECRET\_KEY, DJANGO\_DEBUG, ALLOWED\_HOSTS | Django | Debug is false in staging and production |
| DATABASE\_URL | Django and jobs | Railway Postgres connection |
| AWS\_ENDPOINT\_URL, AWS\_S3\_BUCKET\_NAME, AWS\_ACCESS\_KEY\_ID, AWS\_SECRET\_ACCESS\_KEY, AWS\_DEFAULT\_REGION | Storage | Railway can inject the bucket credentials into the service |
| GMAIL\_CLIENT\_ID, GMAIL\_CLIENT\_SECRET, GMAIL\_REFRESH\_TOKEN, GMAIL\_LABEL | Capture | Read-only scope |
| LLM\_PROVIDER, LLM\_MODEL\_EXTRACT | AI client | Pin the exact model version |
| GEMINI\_API\_KEY, OPENAI\_API\_KEY | AI client | Paid-tier keys |
| DAILY\_COST\_CAP\_USD | AI client | Stops processing when reached |
| MONDAY\_API\_TOKEN, MONDAY\_BOARD\_ID | monday.com sync | Sprint 5 |
| EMAIL\_HOST, EMAIL\_HOST\_USER, EMAIL\_HOST\_PASSWORD | Digest | Sprint 5 |
| SENTRY\_DSN, HEARTBEAT\_URL | Monitoring | Sprint 2 |
| PIPELINE\_ENABLED | Kill switch | false stops all processing |

## Appendix B: Repository layout

```
grant-pipeline/
  manage.py
  config/                 settings, urls, wsgi
  review/                 Django app: model mappings and admin screens
  pipeline/
    ingestion/            gmail_client, email_parser, attachment_handler, storage
    extraction/           text_extractor, pdf_extractor (only if needed), schemas
    llm/                  base interface, gemini, openai
    validation/           structural, field, cross-field and grounding checks
    opportunities/        service, repository, merge, funders
    scoring/              gate, scorer
    drafting/             generator, checks
    evaluation/           evaluator, metrics
    integrations/         monday
    orchestration/        ingest_message, process_message
  db/migrations/          001 (live), 002, 003 as plain SQL
  prompts/                extract_v1.md, score_v1.md, draft_v1.md
  tests/                  unit, integration, fixtures
  docs/                   decisions.md, runbook.md
  Dockerfile, requirements.txt, .env.example, README.md
```

Folder names are lowercase, including orchestration, to avoid problems across operating systems.

## Appendix C: Phase Two backlog (starter)

- Deadline calendar and timeline module, built on opportunity\_dates
- Funder enrichment: asset size and 990 data for the $10M+ preference
- Reading full funder pages, if the terms allow it
- Learning from the writer's edits and decisions
- Additional alert sources
- Claude as an additional AI provider when access arrives
- A reporting view for leadership
