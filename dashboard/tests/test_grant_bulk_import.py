import unittest
from io import BytesIO

from openpyxl import Workbook

from app.api.grant_imports import _csv_records, _xlsx_records
from app.extraction.grant_finder_validation import validate_grant_finder_record


class GrantBulkFileParsingTests(unittest.TestCase):
    def test_csv_maps_opportunity_and_defaults_unknown_fields_safely(self):
        data = (
            "Opportunity,Funder,Published Amount Max,Official URL\n"
            "Pediatric Family Fund,Example Foundation,25000,https://example.org/grants\n"
        ).encode()
        rows = _csv_records(data)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Pediatric Family Fund")
        self.assertEqual(rows[0]["published_amount_max"], "25000")
        normalized, _ = validate_grant_finder_record(rows[0], source_text=data.decode())
        self.assertEqual(normalized["disposition"], "Verify")
        self.assertEqual(normalized["support_type"], "other")
        self.assertIn("support_type", normalized["missing_fields"])

    def test_csv_rejects_missing_title_column(self):
        with self.assertRaisesRegex(Exception, "title"):
            _csv_records(b"Funder,Amount\nExample,1000\n")

    def test_csv_rejects_empty_data_rows(self):
        with self.assertRaisesRegex(Exception, "no opportunity rows"):
            _csv_records(b"title,funder\n")

    def test_xlsx_reads_first_worksheet(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["title", "funder", "published_amount_max"])
        sheet.append(["Book Donation Program", "Books Foundation", 1000])
        output = BytesIO()
        workbook.save(output)
        rows = _xlsx_records(output.getvalue())
        self.assertEqual(rows[0]["title"], "Book Donation Program")
        self.assertEqual(rows[0]["published_amount_max"], "1000")
        normalized, _ = validate_grant_finder_record(rows[0])
        self.assertEqual(normalized["disposition"], "Verify")
        self.assertEqual(normalized["support_type"], "other")

    def test_unknown_or_missing_evidence_is_not_ready_for_review(self):
        row = {
            "title": "Community Grant",
            "funder": "Example",
            "support_type": "cash_grant",
            "program": "Organization-wide support",
            "disposition": "Ready for review",
            "timing": "Unknown",
            "discovery_urls": [],
            "source_conflicts": [],
            "missing_fields": [],
            "requirements": [],
            "official_url": "https://example.org",
            "applicant_route": "501(c)(3)",
            "eligibility_and_restrictions": "Nonprofits may apply",
            "evidence_text": None,
        }
        result, warnings = validate_grant_finder_record(row)
        self.assertIsNotNone(result)
        self.assertEqual(result["disposition"], "Verify")
        self.assertTrue(warnings)


if __name__ == "__main__":
    unittest.main()
