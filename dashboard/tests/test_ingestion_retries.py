"""Regression tests for bounded Gmail ingestion retries."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from fastapi import HTTPException

from app.api import ingestion
from app.orchestration import process_scheduled_message
from app.orchestration.retry_policy import (
    MAX_ATTEMPTS,
    failure_schedule,
    retry_delay_seconds,
)


class RetryPolicyTests(unittest.TestCase):
    def test_exponential_backoff_is_capped(self):
        self.assertEqual(retry_delay_seconds(1), 60)
        self.assertEqual(retry_delay_seconds(2), 120)
        self.assertEqual(retry_delay_seconds(5), 960)
        self.assertEqual(retry_delay_seconds(8), 3600)

    def test_delay_requires_a_failed_attempt(self):
        with self.assertRaises(ValueError):
            retry_delay_seconds(0)

    def test_failure_schedules_retry_until_maximum_attempts(self):
        now = datetime(2026, 11, 13, tzinfo=timezone.utc)

        self.assertEqual(
            failure_schedule(1, now=now),
            ("failed", now + timedelta(seconds=60)),
        )
        self.assertEqual(failure_schedule(MAX_ATTEMPTS, now=now), ("dead_letter", None))

    def test_unavailable_message_does_not_block_later_candidate(self):
        request = Mock()
        request.execute.return_value = {"messages": [{"id": "deferred"}, {"id": "ready"}]}
        messages_api = Mock()
        messages_api.list.return_value = request
        session_factory = Mock()

        with (
            patch.object(process_scheduled_message, "_completed_ids", return_value=set()),
            patch.object(
                process_scheduled_message, "_claim", side_effect=[False, True]
            ) as claim,
            patch.object(
                process_scheduled_message,
                "_process_claimed_message",
                return_value={"status": "processed", "message_id": "ready", "opportunities": 1},
            ) as process,
        ):
            result, next_page = process_scheduled_message._process_page(
                Mock(), messages_api, session_factory, None, "grant-intake"
            )

        self.assertEqual(result["message_id"], "ready")
        self.assertIsNone(next_page)
        self.assertEqual(
            claim.call_args_list,
            [call(session_factory, "deferred"), call(session_factory, "ready")],
        )
        process.assert_called_once()


class ManualRetryTests(unittest.TestCase):
    def _invoke(self, role: str, run_status: str):
        run = SimpleNamespace(
            status=run_status,
            attempts=MAX_ATTEMPTS,
            started_at=datetime.now(timezone.utc),
            next_retry_at=datetime.now(timezone.utc),
            processed_at=None,
            opportunity_count=3,
            last_error="ValueError",
        )
        db = Mock()
        db.scalar.return_value = role
        db.get.return_value = run

        @contextmanager
        def worker():
            yield db

        with patch.object(ingestion, "_worker", worker):
            result = ingestion.retry_ingestion_run(
                "gmail-message-id", {"id": "11111111-1111-4111-8111-111111111111"}
            )
        return result, run, db

    def test_admin_can_retry_dead_letter_and_attempts_reset(self):
        result, run, db = self._invoke("admin", "dead_letter")

        self.assertEqual(result, {"message_id": "gmail-message-id", "status": "pending"})
        self.assertEqual(run.attempts, 0)
        self.assertIsNone(run.started_at)
        self.assertIsNone(run.next_retry_at)
        self.assertIsNone(run.opportunity_count)
        self.assertIsNone(run.last_error)
        db.commit.assert_called_once()

    def test_non_admin_cannot_retry(self):
        with self.assertRaises(HTTPException) as raised:
            self._invoke("viewer", "failed")

        self.assertEqual(raised.exception.status_code, 403)

class ManualRunTests(unittest.TestCase):
    def _invoke(self, role: str):
        db = Mock()
        db.scalar.return_value = role

        @contextmanager
        def worker():
            yield db

        weekly = {"grant_finder_start": {"status": "started"},
                  "grant_finder_collect": {"checked": 0, "results": []},
                  "gmail_ingestion": {"status": "processed", "processed": 2, "failed": 0, "attempted": 2}}
        with (
            patch.object(ingestion, "_worker", worker),
            patch.object(ingestion.cron, "run_weekly_jobs", return_value=weekly) as run_weekly,
        ):
            result = ingestion.run_ingestion_now({"id": "11111111-1111-4111-8111-111111111111"})
        return result, run_weekly

    def test_admin_runs_the_same_jobs_as_the_weekly_cron(self):
        result, run_weekly = self._invoke("admin")

        self.assertEqual(result["gmail_ingestion"]["processed"], 2)
        self.assertEqual(result["grant_finder_start"]["status"], "started")
        run_weekly.assert_called_once_with()

    def test_non_admin_cannot_run(self):
        for role in ("viewer", "contributor", "grant_writer", None):
            with self.subTest(role=role), self.assertRaises(HTTPException) as raised:
                self._invoke(role)
            self.assertEqual(raised.exception.status_code, 403)

    def test_invalid_session_is_rejected(self):
        db = Mock()

        @contextmanager
        def worker():
            yield db

        with patch.object(ingestion, "_worker", worker), self.assertRaises(HTTPException) as raised:
            ingestion.run_ingestion_now({"id": "not-a-uuid"})
        self.assertEqual(raised.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()


class BatchPaginationTests(unittest.TestCase):
    def test_stopping_mid_page_keeps_current_page_for_next_invocation(self):
        request = Mock()
        request.execute.return_value = {
            "messages": [{"id": "one"}, {"id": "two"}],
            "nextPageToken": "page-two",
        }
        messages_api = Mock()
        messages_api.list.return_value = request

        with (
            patch.object(process_scheduled_message, "_completed_ids", return_value=set()),
            patch.object(process_scheduled_message, "_claim", return_value=True),
            patch.object(
                process_scheduled_message,
                "_process_claimed_message",
                return_value={"status": "processed", "message_id": "one", "opportunities": 1},
            ),
            patch.object(process_scheduled_message.time, "monotonic", side_effect=[1.0, 1.0]),
        ):
            results, next_page = process_scheduled_message._process_batch_page(
                Mock(), messages_api, Mock(), "page-one", "grant-intake", 1, 10.0
            )

        self.assertEqual([row["message_id"] for row in results], ["one"])
        self.assertEqual(next_page, "page-one")
