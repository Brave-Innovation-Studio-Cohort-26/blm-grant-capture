"""Regression coverage for unified material-change audit records."""

from datetime import date
from decimal import Decimal
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app.db.models import AuditEvent
from app.pipeline.audit import _safe_snapshot, record_audit
from app.api.pipeline import _snapshot


class AuditSnapshotTests(unittest.TestCase):
    def test_money_and_dates_are_serialized_without_precision_loss(self):
        snapshot = _safe_snapshot({
            "amount": Decimal("1234567890.12"),
            "received_on": date(2026, 11, 17),
        })
        self.assertEqual(snapshot["amount"], "1234567890.12")
        self.assertEqual(snapshot["received_on"], "2026-11-17")

    def test_free_text_notes_are_redacted(self):
        snapshot = _safe_snapshot({"notes": "private details", "note": "bank reference", "status": "approved"})
        self.assertEqual(snapshot, {
            "notes": "[redacted]", "note": "[redacted]", "status": "approved"
        })

    def test_none_snapshot_is_preserved_for_create_events(self):
        self.assertIsNone(_safe_snapshot(None))

    def test_recorder_adds_attributable_event_without_committing(self):
        db = Mock()
        record_audit(
            db,
            entity_type="application",
            entity_id=42,
            action="update",
            actor={"id": "11111111-1111-4111-8111-111111111111", "email": "reviewer@example.org"},
            before={"requested_amount": Decimal("100.00")},
            after={"requested_amount": Decimal("125.00")},
        )
        db.commit.assert_not_called()
        event = db.add.call_args.args[0]
        self.assertIsInstance(event, AuditEvent)
        self.assertEqual(event.entity_id, "42")
        self.assertEqual(event.actor_email, "reviewer@example.org")
        self.assertEqual(event.before_state, {"requested_amount": "100.00"})
        self.assertEqual(event.after_state, {"requested_amount": "125.00"})


    def test_opportunity_snapshot_includes_review_and_qualification_state(self):
        opportunity = SimpleNamespace(
            title="Grant", funder="Foundation", program="General/Other", cycle="2027",
            stage=2, outcome="pending", reviewed=True, qualified=True,
            timeline="Annual", decision_process="Board review",
            award_amount=Decimal("1000.00"), deadline=date(2027, 1, 1),
            notes="sensitive", status="pending", source="email", version=4,
        )
        snapshot = _snapshot(opportunity)
        self.assertTrue(snapshot["reviewed"])
        self.assertTrue(snapshot["qualified"])
        self.assertEqual(snapshot["version"], 4)
        self.assertEqual(snapshot["source"], "email")


if __name__ == "__main__":
    unittest.main()
