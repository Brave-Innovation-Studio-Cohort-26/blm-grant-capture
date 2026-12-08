"""Table-driven regression tests for extracted grant field validation."""

from datetime import date
from decimal import Decimal
import unittest
from unittest.mock import patch

from app.extraction import validation


class FixedDate(date):
    """Freeze today's date so deadline range tests are deterministic."""

    @classmethod
    def today(cls):
        return cls(2026, 12, 8)


class DeadlineValidationTests(unittest.TestCase):
    def test_deadline_values_are_parsed_or_dropped(self):
        cases = (
            ("missing", None, None),
            ("blank", "   ", None),
            ("valid_lower_boundary", "2000-01-01", date(2000, 1, 1)),
            ("valid_current_year", "2026-12-31", date(2026, 12, 31)),
            ("valid_future_boundary", "2031-12-31", date(2031, 12, 31)),
            ("malformed", "not-a-date", None),
            ("impossible_calendar_date", "2027-02-29", None),
            ("before_supported_range", "1999-12-31", None),
            ("after_supported_range", "2032-01-01", None),
        )

        with patch.object(validation, "date", FixedDate):
            for label, value, expected in cases:
                with self.subTest(label=label):
                    self.assertEqual(validation.parse_deadline(value, "Test grant"), expected)

    def test_non_string_deadlines_are_dropped_without_raising(self):
        for value in (123, object()):
            with self.subTest(value_type=type(value).__name__):
                self.assertIsNone(validation.parse_deadline(value, "Test grant"))


class AwardAmountValidationTests(unittest.TestCase):
    def test_award_amount_values_are_normalized_or_dropped(self):
        cases = (
            ("missing", None, None),
            ("positive_integer", 1000, Decimal("1000.00")),
            ("positive_fraction", 1250.5, Decimal("1250.50")),
            ("decimal_string", "99.99", Decimal("99.99")),
            ("round_to_cents", 12.345, Decimal("12.34")),
            ("zero", 0, None),
            ("negative", -0.01, None),
            ("nan", float("nan"), None),
            ("positive_infinity", float("inf"), None),
            ("negative_infinity", float("-inf"), None),
            ("above_maximum", "10000000000.00", None),
            ("malformed", "not-an-amount", None),
        )

        for label, value, expected in cases:
            with self.subTest(label=label):
                self.assertEqual(validation.parse_amount(value, "Test grant"), expected)

    def test_amount_at_maximum_is_accepted(self):
        self.assertEqual(
            validation.parse_amount("9999999999.99", "Test grant"),
            validation.MAX_AMOUNT,
        )


if __name__ == "__main__":
    unittest.main()
