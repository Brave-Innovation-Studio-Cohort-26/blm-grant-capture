-- ============================================================
-- Brave Like Me — grant capture & matching schema
-- Scope: Gmail alert ingestion -> extraction -> dedupe -> fit scoring
-- Target: Postgres 16
-- ============================================================

CREATE SCHEMA IF NOT EXISTS grants;
CREATE EXTENSION IF NOT EXISTS pg_trgm;      -- fuzzy title/funder matching
CREATE EXTENSION IF NOT EXISTS pgcrypto;     -- gen_random_uuid(), digest()

-- ------------------------------------------------------------
-- 1. RAW LAYER — immutable record of what arrived
-- ------------------------------------------------------------
-- Never edited after insert. Everything downstream is derived and
-- can be rebuilt from here by bumping parser_version and re-running.

CREATE TABLE grants.ingested_messages (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    gmail_message_id    text        NOT NULL UNIQUE,   -- idempotency key
    gmail_thread_id     text,
    sender              text        NOT NULL,
    subject             text,
    received_at         timestamptz NOT NULL,
    raw_s3_key          text        NOT NULL,          -- full MIME in S3
    body_text           text,                          -- stripped, for extraction
    alert_type          text        NOT NULL DEFAULT 'unknown'
        CHECK (alert_type IN ('gs_insider','gs_saved_search','gs_state_alert',
                              'grants_gov','other','unknown')),
    parsed_at           timestamptz,
    parser_version      int,
    parse_error         text,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON grants.ingested_messages (received_at DESC);
CREATE INDEX ON grants.ingested_messages (parsed_at)
    WHERE parsed_at IS NULL;                           -- the work queue

-- ------------------------------------------------------------
-- 2. FUNDERS — with alias handling, because names never match
-- ------------------------------------------------------------

CREATE TABLE grants.funders (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    canonical_name  text NOT NULL,
    ein             char(9) UNIQUE,                    -- real key when available
    website         text,
    funder_type     text CHECK (funder_type IN
                        ('private_foundation','community_foundation',
                         'corporate','government_federal','government_state',
                         'government_local','other')),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON grants.funders USING gin (canonical_name gin_trgm_ops);

CREATE TABLE grants.funder_aliases (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    funder_id    bigint NOT NULL REFERENCES grants.funders(id) ON DELETE CASCADE,
    alias        text   NOT NULL,
    source       text   NOT NULL,
    confirmed_by text,                                 -- NULL = machine-guessed
    confirmed_at timestamptz,
    UNIQUE (funder_id, alias)
);

-- ------------------------------------------------------------
-- 3. SIGHTINGS — one occurrence of an opportunity in one message
-- ------------------------------------------------------------
-- Many sightings collapse into one opportunity. Keeping them separate
-- means the dedupe job can be wrong and re-run without data loss.

CREATE TABLE grants.sightings (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id        bigint NOT NULL REFERENCES grants.ingested_messages(id)
                             ON DELETE CASCADE,
    opportunity_id    bigint,                          -- NULL until deduped; FK is
                                                       -- added in section 4, once
                                                       -- grants.opportunities exists
    raw_title         text NOT NULL,
    raw_blurb         text,
    raw_link          text,                            -- as written (tracker URL)
    canonical_link    text,                            -- after redirect resolution
    link_hash         text,                            -- sha256(canonical_link)
    extracted         jsonb NOT NULL,                  -- full model output
    parser_version    int  NOT NULL,
    match_method      text CHECK (match_method IN
                          ('link_hash','trigram','manual','new')),
    match_confidence  numeric(3,2),
    created_at        timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON grants.sightings (opportunity_id);
CREATE INDEX ON grants.sightings (link_hash);
CREATE INDEX ON grants.sightings (opportunity_id)
    WHERE opportunity_id IS NULL;                      -- dedupe work queue

-- ------------------------------------------------------------
-- 4. OPPORTUNITIES — the canonical deduped record
-- ------------------------------------------------------------

CREATE TABLE grants.opportunities (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    funder_id       bigint REFERENCES grants.funders(id) ON DELETE RESTRICT,
    title           text NOT NULL,
    canonical_url   text,
    url_hash        text UNIQUE,

    -- deadlines: several real shapes, all nullable
    deadline_type   text NOT NULL DEFAULT 'unknown'
        CHECK (deadline_type IN ('fixed','rolling','loi_then_full',
                                 'quarterly','unknown')),
    loi_due_on      date,
    proposal_due_on date,

    amount_min      numeric(12,2),
    amount_max      numeric(12,2),
    geographies     text[],                            -- served areas
    focus_areas     text[],                            -- GrantStation taxonomy labels
    support_types   text[],                            -- GrantStation taxonomy labels
    eligibility_raw text,

    -- provenance: gate must not run on email-only data
    enrichment_state text NOT NULL DEFAULT 'email_only'
        CHECK (enrichment_state IN ('email_only','fetched','manual_verified','stale')),
    enriched_at      timestamptz,
    field_sources    jsonb,      -- {"deadline":"funder_page","amount_max":"email"}

    licensed_source  boolean NOT NULL DEFAULT false,   -- true if GrantStation-derived
    status           text NOT NULL DEFAULT 'new'
        CHECK (status IN ('new','screening','eligible','ineligible',
                          'pursuing','passed','expired')),
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),

    CHECK (amount_max IS NULL OR amount_min IS NULL OR amount_max >= amount_min),
    CHECK (deadline_type <> 'fixed' OR proposal_due_on IS NOT NULL)
);

CREATE INDEX ON grants.opportunities USING gin (title gin_trgm_ops);
CREATE INDEX ON grants.opportunities (proposal_due_on)
    WHERE proposal_due_on IS NOT NULL AND status NOT IN ('passed','expired');
CREATE INDEX ON grants.opportunities USING gin (focus_areas);
CREATE INDEX ON grants.opportunities (enrichment_state)
    WHERE enrichment_state = 'email_only';             -- enrichment work queue

-- Resolves the forward reference from section 3: sightings is declared first
-- because a sighting exists before the opportunity it collapses into. The
-- constraint name matches what an inline REFERENCES clause would have generated.
ALTER TABLE grants.sightings
    ADD CONSTRAINT sightings_opportunity_id_fkey
    FOREIGN KEY (opportunity_id) REFERENCES grants.opportunities(id)
    ON DELETE SET NULL;

-- ------------------------------------------------------------
-- 5. MATCH PROFILE — what "fits Brave Like Me" means, versioned
-- ------------------------------------------------------------
-- Versioned so a score stays interpretable after the criteria change.
-- Exactly one row is active at a time.
--
-- NOTE: geographies / focus_areas / support_types mirror the GrantStation
-- saved search and are ALREADY applied upstream. They live here for audit and
-- for non-GrantStation sources (grants.gov, page watchers) that aren't filtered.
-- The gate's real work is min_award, lead time, and hard_exclusions.

CREATE TABLE grants.match_profile (
    version           int PRIMARY KEY,
    is_active         boolean NOT NULL DEFAULT false,
    org_type          text,                            -- e.g. '501c3_public_charity'
    ein               char(9),
    annual_budget     numeric(12,2),
    geographies       text[]  NOT NULL,
    focus_areas       text[]  NOT NULL,
    support_types     text[]  NOT NULL,
    populations_served text[],
    hard_exclusions   text[],                          -- religious, matching funds, re-granting
    min_award         numeric(12,2),                   -- below this, not worth the hours
    min_lead_days     int     NOT NULL DEFAULT 31,     -- mirrors the GS deadline filter
    notes             text,
    created_at        timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX ON grants.match_profile (is_active) WHERE is_active;

-- ------------------------------------------------------------
-- 6. FIT SCORES — hard gate result + soft score, kept separate
-- ------------------------------------------------------------
-- eligibility_passed is computed in SQL from hard criteria.
-- score is the LLM rubric, only run on rows that passed.

CREATE TABLE grants.fit_scores (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opportunity_id      bigint NOT NULL REFERENCES grants.opportunities(id)
                               ON DELETE CASCADE,
    profile_version     int    NOT NULL REFERENCES grants.match_profile(version),
    eligibility_passed  boolean NOT NULL,
    failed_criteria     text[],                        -- why it was gated out
    score               int CHECK (score BETWEEN 0 AND 100),
    rationale           text,
    rubric_version      text,
    model               text,
    scored_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (opportunity_id, profile_version, rubric_version)
);

CREATE INDEX ON grants.fit_scores (opportunity_id, scored_at DESC);

-- ------------------------------------------------------------
-- 7. SEED — from the GrantStation saved search (source: Wesley)
-- ------------------------------------------------------------
-- Strings below are GrantStation's own taxonomy labels, kept verbatim so
-- extracted values compare exactly. Do not paraphrase them.
-- TODO: org_type, ein, annual_budget, hard_exclusions, min_award unconfirmed.

INSERT INTO grants.match_profile (
    version, is_active, geographies, focus_areas, support_types, min_lead_days, notes
) VALUES (
    1, true,
    ARRAY['Indiana','Kentucky','Louisiana','Ohio','Connecticut'],
    ARRAY['General Health & Wellness',
          'Animal Assisted Therapy',
          'Healthcare Delivery/Access',
          'Hospitals/Clinics',
          'Parental/Child Health'],
    ARRAY['Events/Sponsorships',
          'General Operating Support',
          'Project/Program Support'],
    31,
    'Mirrors GrantStation saved search, deadline filter 31-90 days. '
    'Upstream filter means alerts arrive pre-screened on these four axes.'
);

-- ------------------------------------------------------------
-- 8. EVAL HARNESS — steps 6 & 7 of Phase One
-- ------------------------------------------------------------
-- Ground truth, hand-labelled once, from REAL emails. Segmentation is
-- scored separately from extraction: an email containing 10 opportunities
-- where the model finds 8 and nails all 8 is 100% "accurate" and has
-- silently lost two grants.

CREATE TABLE grants.golden_messages (
    message_id        bigint PRIMARY KEY REFERENCES grants.ingested_messages(id)
                             ON DELETE CASCADE,
    opportunity_count int    NOT NULL,        -- how many a human found in it
    labelled_by       text   NOT NULL,
    labelled_at       timestamptz NOT NULL DEFAULT now(),
    notes             text
);

CREATE TABLE grants.golden_extractions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id      bigint NOT NULL REFERENCES grants.golden_messages(message_id)
                           ON DELETE CASCADE,
    ordinal         int    NOT NULL,          -- nth opportunity in the email
    funder_name     text,
    title           text,
    raw_link        text,
    deadline_type   text,
    proposal_due_on date,
    amount_min      numeric(12,2),
    amount_max      numeric(12,2),
    support_types   text[],
    focus_areas     text[],
    UNIQUE (message_id, ordinal)
);

CREATE TABLE grants.eval_runs (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    prompt_version   text NOT NULL,
    model            text NOT NULL,
    run_at           timestamptz NOT NULL DEFAULT now(),
    messages_scored  int  NOT NULL,
    -- segmentation: did we find every opportunity in the email?
    seg_recall       numeric(4,3),            -- found / actually present
    seg_precision    numeric(4,3),            -- found / hallucinated+found
    -- per-field accuracy on correctly segmented items
    field_scores     jsonb NOT NULL,          -- {"proposal_due_on":0.97, ...}
    passed           boolean,
    notes            text
);

CREATE TABLE grants.eval_field_errors (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    eval_run_id    bigint NOT NULL REFERENCES grants.eval_runs(id) ON DELETE CASCADE,
    message_id     bigint NOT NULL,
    ordinal        int,
    field_name     text   NOT NULL,
    expected       text,
    actual         text,
    error_kind     text CHECK (error_kind IN
                       ('missed_opportunity','hallucinated_opportunity',
                        'wrong_value','null_when_present','value_when_absent'))
);

CREATE INDEX ON grants.eval_field_errors (eval_run_id, field_name);

-- Acceptance thresholds — set these BEFORE iterating, not after.
--   seg_recall              >= 1.00   (a missed grant is unrecoverable)
--   proposal_due_on         >= 1.00   exact, or explicitly null
--   funder_name             >= 0.95   trigram similarity
--   raw_link                >= 1.00   exact
--   amount_min/max          >= 0.90   exact, or explicitly null
--   support/focus arrays    >= 0.90   set overlap
-- "Explicitly null" counts as correct. A confident wrong deadline is the
-- single most expensive failure mode in this pipeline.

-- ------------------------------------------------------------
-- 9. The digest query this schema exists to answer
-- ------------------------------------------------------------
-- SELECT o.title, f.canonical_name, o.proposal_due_on, s.score, s.rationale
-- FROM grants.opportunities o
-- JOIN grants.fit_scores  s ON s.opportunity_id = o.id
-- JOIN grants.match_profile p ON p.version = s.profile_version AND p.is_active
-- LEFT JOIN grants.funders f ON f.id = o.funder_id
-- WHERE s.eligibility_passed
--   AND o.enrichment_state IN ('fetched','manual_verified')
--   AND o.status = 'new'
--   AND (o.deadline_type = 'rolling'
--        OR o.proposal_due_on >= current_date)
-- ORDER BY s.score DESC, o.proposal_due_on NULLS LAST;
