-- Smoke test for 001_grants_capture.sql.
--
-- Walks the FK chain ingested_message -> sighting -> opportunity -> fit_score,
-- then runs the digest query from section 9 of the migration and asserts it
-- returns the row. Everything runs inside one transaction that is ROLLED BACK,
-- so this leaves no data behind and is safe to re-run.
--
--   make db-test

\set ON_ERROR_STOP 1
BEGIN;

\echo '=== 1. FK chain ==='

INSERT INTO grants.funders (canonical_name, ein, funder_type)
VALUES ('Smoke Test Foundation', '000000000', 'private_foundation');

INSERT INTO grants.ingested_messages
    (gmail_message_id, sender, subject, received_at, raw_s3_key, body_text,
     alert_type, parsed_at, parser_version)
VALUES
    ('smoke-test-msg-1', 'alerts@grantstation.com', 'GrantStation Insider',
     now(), 's3://smoke-test/msg-1.eml', 'fake body', 'gs_insider', now(), 1);

INSERT INTO grants.opportunities
    (funder_id, title, canonical_url, url_hash, deadline_type, proposal_due_on,
     amount_min, amount_max, geographies, focus_areas, support_types,
     enrichment_state, enriched_at, status)
SELECT f.id, 'Smoke Test Wellness Grant', 'https://example.org/grant',
       encode(digest('https://example.org/grant', 'sha256'), 'hex'),
       'fixed', current_date + 45, 5000, 25000,
       ARRAY['Ohio'], ARRAY['General Health & Wellness'],
       ARRAY['Project/Program Support'],
       'fetched', now(), 'new'
FROM grants.funders f WHERE f.ein = '000000000';

INSERT INTO grants.sightings
    (message_id, opportunity_id, raw_title, raw_link, canonical_link, link_hash,
     extracted, parser_version, match_method, match_confidence)
SELECT m.id, o.id, 'Smoke Test Wellness Grant', 'https://track.example/x',
       o.canonical_url, o.url_hash,
       '{"title":"Smoke Test Wellness Grant"}'::jsonb, 1, 'new', 1.00
FROM grants.ingested_messages m, grants.opportunities o
WHERE m.gmail_message_id = 'smoke-test-msg-1' AND o.url_hash IS NOT NULL
  AND o.title = 'Smoke Test Wellness Grant';

INSERT INTO grants.fit_scores
    (opportunity_id, profile_version, eligibility_passed, score, rationale,
     rubric_version, model)
SELECT o.id, 1, true, 82, 'Ohio, health & wellness, program support.',
       'rubric-v1', 'smoke-test'
FROM grants.opportunities o WHERE o.title = 'Smoke Test Wellness Grant';

SELECT m.gmail_message_id, s.raw_title AS sighting, o.title AS opportunity,
       fs.score
FROM grants.ingested_messages m
JOIN grants.sightings     s  ON s.message_id = m.id
JOIN grants.opportunities o  ON o.id = s.opportunity_id
JOIN grants.fit_scores    fs ON fs.opportunity_id = o.id
WHERE m.gmail_message_id = 'smoke-test-msg-1';

\echo ''
\echo '=== 2. digest query (verbatim from migration section 9) ==='

SELECT o.title, f.canonical_name, o.proposal_due_on, s.score, s.rationale
FROM grants.opportunities o
JOIN grants.fit_scores  s ON s.opportunity_id = o.id
JOIN grants.match_profile p ON p.version = s.profile_version AND p.is_active
LEFT JOIN grants.funders f ON f.id = o.funder_id
WHERE s.eligibility_passed
  AND o.enrichment_state IN ('fetched','manual_verified')
  AND o.status = 'new'
  AND (o.deadline_type = 'rolling'
       OR o.proposal_due_on >= current_date)
ORDER BY s.score DESC, o.proposal_due_on NULLS LAST;

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n
    FROM grants.opportunities o
    JOIN grants.fit_scores  s ON s.opportunity_id = o.id
    JOIN grants.match_profile p ON p.version = s.profile_version AND p.is_active
    LEFT JOIN grants.funders f ON f.id = o.funder_id
    WHERE s.eligibility_passed
      AND o.enrichment_state IN ('fetched','manual_verified')
      AND o.status = 'new'
      AND (o.deadline_type = 'rolling' OR o.proposal_due_on >= current_date)
      AND o.title = 'Smoke Test Wellness Grant';
    IF n <> 1 THEN
        RAISE EXCEPTION 'FAIL: digest returned % rows for the smoke opportunity, expected 1', n;
    END IF;
    RAISE NOTICE 'PASS: FK chain holds and digest returns the smoke row';
END $$;

ROLLBACK;
