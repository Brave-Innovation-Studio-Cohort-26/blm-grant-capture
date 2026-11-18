-- Database-level integrity for cycle-specific applications and award receipts.
-- API checks remain in place for actionable errors; triggers protect alternate writers.
BEGIN;

-- NOT VALID avoids failing deployment on historical rows immediately while enforcing
-- the rule for new/updated rows. Run the validation queries before validating constraints.
ALTER TABLE grants.grant_applications
    ADD CONSTRAINT grant_applications_approved_amount_check
        CHECK (outcome <> 'approved' OR awarded_amount IS NOT NULL) NOT VALID,
    ADD CONSTRAINT grant_applications_denied_amount_check
        CHECK (outcome <> 'denied' OR awarded_amount IS NULL) NOT VALID;

CREATE OR REPLACE FUNCTION grants.enforce_application_award_integrity()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    received_total numeric(14,2);
BEGIN
    IF NEW.outcome = 'approved' AND NEW.awarded_amount IS NULL THEN
        RAISE EXCEPTION 'approved applications require an awarded amount'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.outcome = 'denied' AND NEW.awarded_amount IS NOT NULL THEN
        RAISE EXCEPTION 'denied applications cannot have an awarded amount'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.draft_status = 'submitted' AND NEW.submitted_at IS NULL THEN
        RAISE EXCEPTION 'submitted applications require submitted_at'
            USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(sum(amount), 0) INTO received_total
    FROM grants.grant_receipts
    WHERE application_id = NEW.id;

    IF received_total > COALESCE(NEW.awarded_amount, 0) THEN
        RAISE EXCEPTION 'recorded receipts exceed the application award'
            USING ERRCODE = '23514';
    END IF;
    IF received_total > 0 AND NEW.outcome <> 'approved' THEN
        RAISE EXCEPTION 'applications with receipts must remain approved'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS grant_applications_integrity ON grants.grant_applications;
CREATE TRIGGER grant_applications_integrity
    BEFORE INSERT OR UPDATE OF outcome, awarded_amount, draft_status, submitted_at
    ON grants.grant_applications
    FOR EACH ROW EXECUTE FUNCTION grants.enforce_application_award_integrity();

CREATE OR REPLACE FUNCTION grants.enforce_receipt_integrity()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    application_outcome text;
    application_award numeric(12,2);
    received_total numeric(14,2);
BEGIN
    -- Serialize all receipt writes for one application, including writers that
    -- bypass the FastAPI endpoint.
    SELECT outcome, awarded_amount INTO application_outcome, application_award
    FROM grants.grant_applications
    WHERE id = NEW.application_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'application not found for receipt' USING ERRCODE = '23503';
    END IF;
    IF application_outcome <> 'approved' OR application_award IS NULL THEN
        RAISE EXCEPTION 'receipts require an approved application with an award'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.received_on > CURRENT_DATE THEN
        RAISE EXCEPTION 'receipt date cannot be in the future' USING ERRCODE = '23514';
    END IF;

    SELECT COALESCE(sum(amount), 0) INTO received_total
    FROM grants.grant_receipts
    WHERE application_id = NEW.application_id
      AND (TG_OP <> 'UPDATE' OR id <> OLD.id);

    IF received_total + NEW.amount > application_award THEN
        RAISE EXCEPTION 'receipt total cannot exceed the recorded award'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS grant_receipts_integrity ON grants.grant_receipts;
CREATE TRIGGER grant_receipts_integrity
    BEFORE INSERT OR UPDATE OF application_id, amount, received_on
    ON grants.grant_receipts
    FOR EACH ROW EXECUTE FUNCTION grants.enforce_receipt_integrity();

COMMIT;
