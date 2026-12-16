import unittest
from datetime import date

from app.extraction.grant_finder_validation import validate_grant_finder_record


def record(**overrides):
    base = {
        "title": "Pediatric Family Support Fund",
        "funder": "Example Foundation",
        "support_type": "cash_grant",
        "program": "Brave Pets",
        "disposition": "Ready for review",
        "disposition_reason": "Official guidance describes eligible pediatric hospital family support.",
        "next_action": "Complete registration",
        "next_deadline": "2026-12-01",
        "full_proposal_deadline": "2027-01-15",
        "timing": "Main window",
        "cycle": "2027",
        "proposed_use": "Hospital family pet reunions",
        "applicant_location": "Cincinnati, OH",
        "project_location": "Cincinnati, OH",
        "beneficiary_area": "Greater Cincinnati",
        "applicant_route": "501(c)(3) nonprofit",
        "published_amount_min": 10000,
        "published_amount_max": 50000,
        "published_quantity": None,
        "historical_award": None,
        "suggested_ask": None,
        "required_step": "Registration",
        "eligibility_and_restrictions": "501(c)(3) applicants and pediatric hospital programs are eligible.",
        "official_url": "https://example.org/grants",
        "source_section": "Eligibility",
        "evidence_text": "Pediatric hospital family support programs may apply.",
        "discovery_urls": ["https://directory.example.org/fund"],
        "permitted_use": "Program staffing",
        "lead_time": None,
        "frequency_limit": None,
        "fulfillment_terms": None,
        "event_date": None,
        "date_checked": "2026-11-25",
        "source_conflicts": [],
        "missing_fields": [],
        "requirements": [],
    }
    base.update(overrides)
    return base


class GrantFinderValidationTests(unittest.TestCase):
    def test_ready_record_requires_evidence_and_route(self):
        result, warnings = validate_grant_finder_record(
            record(), source_text="Pediatric hospital family support programs may apply.",
            as_of=date(2026, 11, 25),
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["disposition"], "Ready for review")
        self.assertEqual(result["timing"], "Urgent")
        self.assertEqual(warnings, [])

    def test_missing_official_route_downgrades_ready_to_verify(self):
        result, warnings = validate_grant_finder_record(
            record(official_url=None), source_text="Pediatric hospital family support programs may apply.",
            as_of=date(2026, 11, 25),
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["disposition"], "Verify")
        self.assertTrue(any("downgraded" in warning.lower() for warning in warnings))

    def test_min_amount_cannot_exceed_maximum(self):
        result, warnings = validate_grant_finder_record(
            record(published_amount_min=60000, published_amount_max=50000)
        )
        self.assertIsNone(result)
        self.assertTrue(any("cannot exceed" in warning for warning in warnings))

    def test_evidence_quote_must_be_found(self):
        result, warnings = validate_grant_finder_record(
            record(), source_text="Some unrelated page."
        )
        self.assertIsNotNone(result)
        self.assertIsNone(result["evidence_text"])
        self.assertIn("evidence_text", result["missing_fields"])
        self.assertTrue(any("not found verbatim" in warning for warning in warnings))

    def test_common_csv_classification_aliases_are_canonicalized(self):
        result, _ = validate_grant_finder_record(
            record(
                support_type="In-Kind",
                program="Brave Friends",
                disposition="ready_for_review",
                timing="rolling",
            )
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["support_type"], "in_kind_donation")
        self.assertEqual(result["program"], "Brave Friends Adventures")
        self.assertEqual(result["disposition"], "Verify")
        self.assertEqual(result["timing"], "Rolling")

    def test_requirement_quotes_must_be_grounded_in_uploaded_source(self):
        result, warnings = validate_grant_finder_record(
            record(requirements=[{
                "description": "Hospital partner required",
                "evidence_text": "A hospital partner must submit the application.",
            }]),
            source_text="Applicants must be registered nonprofits.",
        )
        self.assertIsNotNone(result)
        self.assertIsNone(result["requirements"][0]["evidence_text"])
        self.assertIn("requirements_evidence", result["missing_fields"])
        self.assertEqual(result["disposition"], "Verify")
        self.assertTrue(warnings)

    def test_plain_text_requirements_and_conflicts_are_kept(self):
        # The shapes the agent returned on 2026-12-14, which rejected 4 of 7 grants.
        result, _ = validate_grant_finder_record(
            record(
                requirements=["501(c)(3)", "Online request", "4-week lead time"],
                source_conflicts=["Guidelines PDF dated November 2024; no current version confirmed"],
            ),
            source_text="The foundation funds grants of up to $10,000.",
        )
        self.assertIsNotNone(result)
        self.assertEqual(
            [item["description"] for item in result["requirements"]],
            ["501(c)(3)", "Online request", "4-week lead time"],
        )
        self.assertEqual(result["source_conflicts"][0]["field"], "unspecified")
        self.assertIn("November 2024", result["source_conflicts"][0]["values"][0])

    def test_plain_text_requirements_never_stay_ready_for_review(self):
        result, _ = validate_grant_finder_record(record(disposition="Ready for review", requirements=["501(c)(3)"]))
        self.assertEqual(result["disposition"], "Verify")
        self.assertIn("requirements_evidence", result["missing_fields"])

    def test_blank_requirements_are_dropped_and_bad_shapes_still_rejected(self):
        result, _ = validate_grant_finder_record(record(requirements=["", "N/A", "Signed W9"]))
        self.assertEqual([item["description"] for item in result["requirements"]], ["Signed W9"])
        for bad in ([42], [{"text": "Signed W9"}]):
            with self.subTest(bad):
                self.assertIsNone(validate_grant_finder_record(record(requirements=bad))[0])

    def test_unknown_placeholders_are_normalized_to_missing_values(self):
        result, warnings = validate_grant_finder_record(
            record(
                published_amount_min="Unknown",
                published_amount_max="N/A",
                next_deadline="Unknown",
                official_url="Unknown",
            )
        )
        self.assertIsNotNone(result)
        self.assertIsNone(result["published_amount_min"])
        self.assertIsNone(result["published_amount_max"])
        self.assertIsNone(result["next_deadline"])
        self.assertIsNone(result["official_url"])
        self.assertIn("official_url", result["missing_fields"])

    def test_exclusion_requires_verifiable_evidence(self):
        result, warnings = validate_grant_finder_record(
            record(disposition="Exclude", evidence_text="A rule that is not in this source."),
            source_text="No exclusion rule is stated here.",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["disposition"], "Verify")
        self.assertTrue(any("Exclude was downgraded" in warning for warning in warnings))

    def test_unknown_disposition_is_not_accepted(self):
        result, warnings = validate_grant_finder_record(record(disposition="Maybe"))
        self.assertIsNone(result)
        self.assertTrue(warnings)


if __name__ == "__main__":
    unittest.main()
