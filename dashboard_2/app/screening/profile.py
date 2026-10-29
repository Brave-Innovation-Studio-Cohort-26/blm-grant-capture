"""What "fits Brave Like Me" means, as currently written down.

Version 1 = the match_profile seed from db/migrations/001_grants_capture.sql,
plus the organization's guidelines listed in section 4 of the Phase One plan.
Section 4 records conflicts between the two that the grant team still has to
settle (S5-T1); until then both are applied and the stricter one wins. Change
this by adding a new version, not by editing version 1.
"""

PROFILE_VERSION = 1

ORG = {
    "name": "Brave Like Me Foundation",
    "ein": "92-1218185",
    "programs": ["Brayden's Books (book programs and literacy)"],
    # Not yet confirmed per the plan: legal status, org type, annual budget,
    # leadership demographics. Rules that depend on these come back unclear.
}

# From the match_profile seed (mirrors the GrantStation saved search).
GEOGRAPHIES = ["Indiana", "Kentucky", "Louisiana", "Ohio", "Connecticut"]
# From the guidelines; missing from the seed (plan section 4).
GUIDELINE_GEOGRAPHIES = ["Baltimore, Maryland"]

FOCUS_AREAS = [
    "General Health & Wellness",
    "Animal Assisted Therapy",
    "Healthcare Delivery/Access",
    "Hospitals/Clinics",
    "Parental/Child Health",
]
GUIDELINE_FOCUS_AREAS = ["Book Programs and Literacy"]

SUPPORT_TYPES = ["Events/Sponsorships", "General Operating Support", "Project/Program Support"]

# Guidelines: $10k to $50k awards.
MIN_AWARD = 10_000
MAX_AWARD = 50_000

# Seed: at least 31 days. Guidelines: apply within 2 to 4 months.
MIN_LEAD_DAYS = 31
PREFERRED_LEAD_DAYS = (60, 120)

DISQUALIFIERS = [
    # guidelines
    "serves adults only",
    "pet adoption",
    "applicant must be outside the funder's network / invitation only",
    "applicant annual budget must be $1M or more",
    # match_profile seed
    "religious funder or religious-only purpose",
    "requires matching funds",
    "re-granting",
]
