"""Tests for operational ingestion summary visibility."""

import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from app.api import ingestion


class IngestionSummaryTests(unittest.TestCase):
    def test_summary_returns_aggregate_counts_and_latest_success(self):
        db = Mock()
        result = Mock()
        result.all.return_value = [
            ("pending", 4),
            ("processing", 1),
            ("failed", 2),
            ("dead_letter", 3),
            ("processed", 12),
        ]
        db.execute.return_value = result
        latest = datetime(2026, 11, 18, 7, 0, tzinfo=timezone.utc)
        db.scalar.return_value = latest

        summary = ingestion.ingestion_summary({}, db)

        self.assertEqual(summary["counts"], {
            "pending": 4, "processing": 1, "failed": 2,
            "dead_letter": 3, "processed": 12,
        })
        self.assertEqual(summary["total"], 22)
        self.assertEqual(summary["last_success_at"], latest)
        self.assertNotIn("message_ids", summary)
        db.execute.assert_called_once()
        db.scalar.assert_called_once()

    def test_empty_database_returns_zero_counts(self):
        db = Mock()
        db.execute.return_value.all.return_value = []
        db.scalar.return_value = None

        summary = ingestion.ingestion_summary({}, db)

        self.assertEqual(summary["total"], 0)
        self.assertTrue(all(value == 0 for value in summary["counts"].values()))
        self.assertIsNone(summary["last_success_at"])


if __name__ == "__main__":
    unittest.main()
