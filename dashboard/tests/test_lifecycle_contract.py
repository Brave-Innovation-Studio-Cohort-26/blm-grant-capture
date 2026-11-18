"""Policy-neutral regression tests for the grant lifecycle contract.

These tests lock down behavior already present in ez-v2-review. They deliberately
do not invent application, presentation, Grant Setup, or Grant Activation gates;
those requirements remain subject to Foundation approval.
"""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from fastapi import HTTPException

from app.api import pipeline as pipeline_api
from app.pipeline import rules


class SequentialTransitionContractTests(unittest.TestCase):
    """Every successful transition advances exactly one stage."""

    def test_contributor_can_advance_each_later_stage_in_order(self):
        # Award Notification (stage 5) requires a recorded win before setup.
        for stage in (2, 3, 4, 6, 7):
            with self.subTest(stage=stage):
                plan = rules.plan_transition(
                    {"stage": stage, "outcome": "pending"},
                    stage + 1,
                    {},
                    "contributor",
                )
                self.assertEqual(plan, {"stage": stage + 1})

        plan = rules.plan_transition(
            {"stage": 5, "outcome": "won"}, 6, {}, "contributor"
        )
        self.assertEqual(plan, {"stage": 6})

    def test_each_later_stage_requires_contributor_permission(self):
        for stage, outcome in (
            (2, "pending"),
            (3, "pending"),
            (4, "pending"),
            (5, "won"),
            (6, "won"),
            (7, "won"),
        ):
            with self.subTest(stage=stage):
                with self.assertRaises(rules.GateError) as raised:
                    rules.plan_transition(
                        {"stage": stage, "outcome": outcome},
                        stage + 1,
                        {},
                        "viewer",
                    )
                self.assertEqual(raised.exception.code, "forbidden")

    def test_all_nonsequential_targets_are_rejected(self):
        for stage in range(rules.LAST_STAGE):
            for target in range(rules.LAST_STAGE + 1):
                if target == stage + 1:
                    continue
                with self.subTest(stage=stage, target=target):
                    outcome = "won" if stage >= rules.AWARD_STAGE else "pending"
                    with self.assertRaises(rules.GateError) as raised:
                        rules.plan_transition(
                            {"stage": stage, "outcome": outcome},
                            target,
                            {},
                            "admin",
                        )
                    self.assertEqual(raised.exception.code, "gate_not_met")

    def test_lost_grants_cannot_advance_from_any_nonfinal_stage(self):
        for stage in range(rules.LAST_STAGE):
            with self.subTest(stage=stage):
                with self.assertRaises(rules.GateError) as raised:
                    rules.plan_transition(
                        {"stage": stage, "outcome": "lost"},
                        stage + 1,
                        {},
                        "admin",
                    )
                self.assertEqual(raised.exception.code, "gate_not_met")

    def test_award_decision_is_limited_to_award_notification(self):
        for stage in (0, 1, 2, 3, 4, 6, 7, 8):
            with self.subTest(stage=stage):
                with self.assertRaises(rules.GateError):
                    rules.plan_award(
                        {"stage": stage, "outcome": "pending"}, "won", "grant_writer"
                    )

    def test_only_grant_writer_can_record_award_decision(self):
        with self.assertRaises(rules.GateError) as raised:
            rules.plan_award(
                {"stage": rules.AWARD_STAGE, "outcome": "pending"},
                "won",
                "contributor",
            )
        self.assertEqual(raised.exception.code, "forbidden")

        self.assertEqual(
            rules.plan_award(
                {"stage": rules.AWARD_STAGE, "outcome": "pending"},
                "won",
                "grant_writer",
            ),
            {"outcome": "won"},
        )

    def test_grant_setup_requires_won_outcome_before_activation_path(self):
        with self.assertRaises(rules.GateError) as raised:
            rules.plan_transition(
                {"stage": rules.AWARD_STAGE, "outcome": "pending"},
                rules.AWARD_STAGE + 1,
                {},
                "contributor",
            )
        self.assertEqual(raised.exception.code, "gate_not_met")
        self.assertEqual(raised.exception.fields, ["outcome"])


class QualifiedGrantIntegrityTests(unittest.TestCase):
    def test_qualified_grant_cannot_have_required_qualification_data_cleared(self):
        grant = {"stage": 2, "outcome": "pending"}
        for field in ("deadline", "award_amount", "timeline", "decision_process"):
            with self.subTest(field=field):
                with self.assertRaises(rules.GateError) as raised:
                    rules.plan_details(grant, {field: None})
                self.assertEqual(raised.exception.code, "gate_not_met")
                self.assertIn(field, raised.exception.fields)

    def test_qualified_grant_can_update_nonqualification_details(self):
        grant = {"stage": 2, "outcome": "pending"}
        self.assertEqual(
            rules.plan_details(grant, {"notes": "Updated context"}),
            {"notes": "Updated context"},
        )

    def test_unqualified_grant_can_edit_qualification_fields_before_gate(self):
        grant = {"stage": 1, "outcome": "pending"}
        self.assertEqual(
            rules.plan_details(grant, {"deadline": None, "award_amount": None}),
            {"deadline": None, "award_amount": None},
        )


class PipelineApiConcurrencyContractTests(unittest.TestCase):
    def test_stale_version_is_rejected_before_write(self):
        opportunity = SimpleNamespace(opportunity_id=42, version=8)
        query_result = Mock()
        query_result.first.return_value = opportunity
        db = Mock()
        db.scalars.return_value = query_result

        with self.assertRaises(HTTPException) as raised:
            pipeline_api._locked(db, opportunity_id=42, version=7)

        self.assertEqual(raised.exception.status_code, 409)

    def test_current_version_returns_locked_opportunity(self):
        opportunity = SimpleNamespace(opportunity_id=42, version=8)
        query_result = Mock()
        query_result.first.return_value = opportunity
        db = Mock()
        db.scalars.return_value = query_result

        result = pipeline_api._locked(db, opportunity_id=42, version=8)

        self.assertIs(result, opportunity)

    def test_missing_opportunity_returns_not_found(self):
        query_result = Mock()
        query_result.first.return_value = None
        db = Mock()
        db.scalars.return_value = query_result

        with self.assertRaises(HTTPException) as raised:
            pipeline_api._locked(db, opportunity_id=404, version=1)

        self.assertEqual(raised.exception.status_code, 404)

    def test_gate_errors_keep_machine_readable_api_shape(self):
        error = rules.GateError(
            "gate_not_met", "Missing approved requirement.", ["evidence"]
        )

        response = pipeline_api._fail(error)

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.detail,
            {
                "code": "gate_not_met",
                "message": "Missing approved requirement.",
                "fields": ["evidence"],
            },
        )


if __name__ == "__main__":
    unittest.main()
