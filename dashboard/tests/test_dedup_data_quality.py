"""Regression tests for conservative opportunity identity and extraction quality."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from sqlalchemy.dialects import postgresql

from app.extraction.schemas import (
    ExtractedOpportunity,
    ExtractedRequirement,
    ExtractionResult,
)
from app.extraction.validation import parse_amount, parse_deadline, validate
from app.opportunities import repository
from app.opportunities.normalization import normalize_identity


def _opportunity(
    title: str,
    *,
    funder: str | None = "Example Funder",
    deadline: str | None = None,
    amount: float | None = None,
    evidence: str = "The Example Grant is open.",
    requirements: list[ExtractedRequirement] | None = None,
) -> ExtractedOpportunity:
    return ExtractedOpportunity(
        title=title,
        funder=funder,
        deadline=deadline,
        award_amount=amount,
        evidence_text=evidence,
        requirements=requirements or [],
    )


class IdentityNormalizationTests(unittest.TestCase):
    def test_normalization_collapses_whitespace_and_case_only(self):
        self.assertEqual(
            normalize_identity("  COMMUNITY  grant\nProgram "),
            "community grant Program".lower(),
        )

    def test_punctuation_is_preserved_to_avoid_false_merges(self):
        self.assertNotEqual(normalize_identity("A-B Grant"), normalize_identity("AB Grant"))

    def test_unknown_funder_does_not_match_a_known_funder(self):
        db = Mock()
        db.scalars.return_value.first.return_value = None

        repository.find_opportunity(db, "Community Grant", None)

        query = db.scalars.call_args.args[0].compile(dialect=postgresql.dialect())
        self.assertIn("grants.opportunities.funder IS NULL", str(query))

    def test_known_funder_prefers_exact_match_to_unknown_funder(self):
        db = Mock()
        db.scalars.return_value.first.return_value = SimpleNamespace(opportunity_id=8)

        repository.find_opportunity(db, "Community Grant", "Example Foundation")

        query = db.scalars.call_args.args[0].compile(dialect=postgresql.dialect())
        self.assertIn("CASE", str(query))
        self.assertIn("grants.opportunities.funder IS NULL", str(query))
        self.assertIn("regexp_replace", str(query))


class ExtractionQualityTests(unittest.TestCase):
    def test_duplicate_titles_with_case_and_whitespace_variants_are_removed(self):
        result = ExtractionResult(
            opportunities=[
                _opportunity("Community Grant"),
                _opportunity("  COMMUNITY   Grant  "),
            ]
        )

        validated = validate(result, "The Example Grant is open.")

        self.assertEqual(len(validated), 1)
        self.assertEqual(validated[0].title, "Community Grant")

    def test_titles_with_meaningful_punctuation_are_not_collapsed(self):
        result = ExtractionResult(
            opportunities=[
                _opportunity("A-B Grant"),
                _opportunity("AB Grant"),
            ]
        )

        self.assertEqual(len(validate(result, "The Example Grant is open.")), 2)

    def test_duplicate_requirements_are_removed_case_and_space_insensitively(self):
        requirements = [
            ExtractedRequirement(
                description="Must be a nonprofit",
                application_type="application",
                evidence_text="Must be a nonprofit",
            ),
            ExtractedRequirement(
                description="  MUST   be a NONPROFIT ",
                application_type="application",
                evidence_text="Must be a nonprofit",
            ),
        ]
        result = ExtractionResult(opportunities=[_opportunity("Community Grant", requirements=requirements)])

        validated = validate(result, "The Example Grant is open. Must be a nonprofit")

        self.assertEqual(len(validated[0].requirements), 1)

    def test_zero_negative_nonfinite_and_overflow_amounts_are_dropped(self):
        for amount in (0, -1, float("nan"), float("inf"), 10_000_000_000):
            with self.subTest(amount=amount):
                self.assertIsNone(parse_amount(amount, "Community Grant"))

    def test_positive_amount_is_quantized_to_cents(self):
        self.assertEqual(parse_amount(1250.5, "Community Grant"), Decimal("1250.50"))

    def test_invalid_and_out_of_range_dates_are_dropped(self):
        self.assertIsNone(parse_deadline("2026-02-30", "Community Grant"))
        self.assertIsNone(parse_deadline("1999-12-31", "Community Grant"))
        future = date.today().year + 6
        self.assertIsNone(parse_deadline(f"{future}-01-01", "Community Grant"))

    def test_valid_deadline_is_preserved(self):
        self.assertEqual(parse_deadline("2026-12-15", "Community Grant"), date(2026, 12, 15))


if __name__ == "__main__":
    unittest.main()
