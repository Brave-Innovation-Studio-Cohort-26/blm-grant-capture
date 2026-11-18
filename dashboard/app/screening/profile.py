"""Versioned organization criteria used by the explicit screening command."""

PROFILE_VERSION = 1

ORG = {
    "name": "Brave Like Me Foundation",
    "ein": "92-1218185",
    "programs": ["Brayden's Books (book programs and literacy)"],
    # Not yet confirmed per the plan: legal status, org type, annual budget,
    # leadership demographics. Rules that depend on these come back unclear.
}

# Organization service geographies.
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

# Require at least 31 days; prefer applications 60 to 120 days before deadline.
MIN_LEAD_DAYS = 31
PREFERRED_LEAD_DAYS = (60, 120)

DISQUALIFIERS = [
    # guidelines
    "serves adults only",
    "pet adoption",
    "applicant must be outside the funder's network / invitation only",
    "applicant annual budget must be $1M or more",
    # Additional eligibility restrictions
    "religious funder or religious-only purpose",
    "requires matching funds",
    "re-granting",
]
