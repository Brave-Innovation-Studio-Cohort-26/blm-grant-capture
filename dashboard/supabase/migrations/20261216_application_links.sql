-- Where to apply for each grant, found automatically. Additive only.
BEGIN;

ALTER TABLE grants.opportunities
    ADD COLUMN IF NOT EXISTS application_url text
        CHECK (application_url LIKE 'https://%'),
    ADD COLUMN IF NOT EXISTS application_url_kind text
        CHECK (application_url_kind IN ('application_form', 'funder_page')),
    ADD COLUMN IF NOT EXISTS application_url_source text
        CHECK (application_url_source IN ('web_search', 'grant_finder')),
    -- Progress of the web search. NULL means it has not been searched yet.
    ADD COLUMN IF NOT EXISTS application_url_status text
        CHECK (application_url_status IN ('checking', 'found', 'not_found', 'error')),
    ADD COLUMN IF NOT EXISTS application_url_note text,
    ADD COLUMN IF NOT EXISTS application_url_checked_at timestamptz;

-- 'automatic' links may be replaced by a better automatic one; 'manual' never is.
ALTER TABLE grants.grant_applications
    ADD COLUMN IF NOT EXISTS portal_url_source text
        CHECK (portal_url_source IN ('automatic', 'manual'));
UPDATE grants.grant_applications SET portal_url_source = 'manual'
    WHERE portal_url IS NOT NULL AND portal_url_source IS NULL;

COMMIT;
