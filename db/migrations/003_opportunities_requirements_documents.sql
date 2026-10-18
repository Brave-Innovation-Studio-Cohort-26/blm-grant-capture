-- ============================================================
-- Opportunities, requirements, and opportunity documents.
--
-- Requirements and documents belong to an opportunity.
-- ============================================================

-- ------------------------------------------------------------
-- 1. OPPORTUNITIES
-- ------------------------------------------------------------

CREATE TABLE grants.opportunities (
    opportunity_id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title                          text NOT NULL,
    funder                         text,
    number_previous_applications   integer NOT NULL DEFAULT 0
                                       CHECK (number_previous_applications >= 0),
    deadline                       date,
    award_amount                   numeric(12,2),
    status                         text NOT NULL DEFAULT 'needs_review'
                                       CHECK (status IN
                                              ('needs_review', 'pending', 'approved',
                                               'rejected', 'in_progress', 'completed',
                                               'expired')),
    created_at                     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX opportunities_status_idx
    ON grants.opportunities (status);

CREATE INDEX opportunities_deadline_idx
    ON grants.opportunities (deadline)
    WHERE deadline IS NOT NULL;

-- ------------------------------------------------------------
-- 2. REQUIREMENTS
-- ------------------------------------------------------------

CREATE TABLE grants.requirements (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opportunity_id        bigint NOT NULL
                              REFERENCES grants.opportunities(opportunity_id)
                              ON DELETE CASCADE,
    description           text NOT NULL,
    application_type      text NOT NULL
                              CHECK (application_type IN
                                     ('email_letter', 'web_form', 'application')),
    evidence_text         text,
    ai_rating             smallint CHECK (ai_rating BETWEEN 0 AND 10),
    created_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX requirements_opportunity_id_idx
    ON grants.requirements (opportunity_id);

-- ------------------------------------------------------------
-- 3. DOCUMENTS
-- ------------------------------------------------------------

CREATE TABLE grants.documents (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    opportunity_id        bigint NOT NULL
                              REFERENCES grants.opportunities(opportunity_id)
                              ON DELETE CASCADE,
    filename              text NOT NULL,
    s3_object_key         text NOT NULL,
    extracted_text        text,
    created_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX documents_opportunity_id_idx
    ON grants.documents (opportunity_id);

