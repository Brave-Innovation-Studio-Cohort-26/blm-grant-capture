"""Application, award decision and receipt integrity regression tests."""

from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from app.api import applications


class ApplicationAwardReceiptIntegrityTests(unittest.TestCase):
    def _invoke(self, fn, *, role="grant_writer", application=None, scalar_values=None, body=None):
        db = Mock()
        db.scalar.side_effect = list(scalar_values or [role])
        db.get.return_value = application

        @contextmanager
        def worker():
            yield db

        with patch.object(applications, "_worker", worker):
            return fn(db, body)

    def test_decision_requires_submitted_application(self):
        application = SimpleNamespace(
            id=10, outcome="pending", submitted_at=None, awarded_amount=None,
            decision_at=None, updated_at=None,
        )
        db = Mock()
        db.scalar.return_value = "grant_writer"
        db.get.return_value = application

        @contextmanager
        def worker():
            yield db

        with patch.object(applications, "_worker", worker):
            with self.assertRaises(HTTPException) as raised:
                applications.record_decision(
                    10, applications.DecisionUpdate(outcome="approved", awarded_amount=Decimal("500")),
                    {"id": "11111111-1111-4111-8111-111111111111", "email": "writer@example.org"},
                )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("Submit the application", raised.exception.detail)

    def test_approved_decision_requires_award_amount(self):
        application = SimpleNamespace(
            id=11, outcome="pending", submitted_at=date(2026, 11, 1),
            awarded_amount=None, decision_at=None, updated_at=None,
        )
        db = Mock()
        db.scalar.return_value = "grant_writer"
        db.get.return_value = application

        @contextmanager
        def worker():
            yield db

        with patch.object(applications, "_worker", worker):
            with self.assertRaises(HTTPException) as raised:
                applications.record_decision(
                    11, applications.DecisionUpdate(outcome="approved"),
                    {"id": "11111111-1111-4111-8111-111111111111", "email": "writer@example.org"},
                )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("requires an awarded amount", raised.exception.detail)

    def test_receipt_cannot_exceed_awarded_total(self):
        application = SimpleNamespace(
            id=12, outcome="approved", awarded_amount=Decimal("1000.00")
        )
        db = Mock()
        db.scalar.side_effect = ["grant_writer", Decimal("900.00")]
        db.get.return_value = application

        @contextmanager
        def worker():
            yield db

        with patch.object(applications, "_worker", worker):
            with self.assertRaises(HTTPException) as raised:
                applications.record_receipt(
                    12,
                    applications.ReceiptCreate(
                        amount=Decimal("150.00"), received_on=date(2026, 11, 20)
                    ),
                    {"id": "11111111-1111-4111-8111-111111111111", "email": "writer@example.org"},
                )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("cannot exceed", raised.exception.detail)
        db.add.assert_not_called()
        db.commit.assert_not_called()

    def test_receipt_requires_an_approved_application(self):
        application = SimpleNamespace(
            id=13, outcome="pending", awarded_amount=None
        )
        db = Mock()
        db.scalar.return_value = "grant_writer"
        db.get.return_value = application

        @contextmanager
        def worker():
            yield db

        with patch.object(applications, "_worker", worker):
            with self.assertRaises(HTTPException) as raised:
                applications.record_receipt(
                    13,
                    applications.ReceiptCreate(
                        amount=Decimal("100.00"), received_on=date(2026, 11, 20)
                    ),
                    {"id": "11111111-1111-4111-8111-111111111111", "email": "writer@example.org"},
                )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("only be recorded", raised.exception.detail)


if __absent__:
    pass
