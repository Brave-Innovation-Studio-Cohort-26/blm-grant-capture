"""PostgreSQL-backed retry and worker-claim tests.

Set TEST_DATABASE_URL to a disposable database initialized by
validate_postgres_migrations.py to enable these tests.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import unittest
import uuid

from sqlalchemy import create_engine, delete
from sqlalchemy.orm import sessionmaker

from app.db.models import IngestionRun
from app.orchestration.process_scheduled_message import _claim, _completed_ids, _finish
from app.orchestration.retry_policy import MAX_ATTEMPTS


DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class PostgresIngestionRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(DATABASE_URL, pool_size=4, max_overflow=4)
        cls.session_factory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.message_id = f"test-{uuid.uuid4()}"

    def tearDown(self):
        with self.session_factory.begin() as db:
            db.execute(
                delete(IngestionRun).where(
                    IngestionRun.gmail_message_id == self.message_id
                )
            )

    def _insert_run(self, **values):
        defaults = {
            "gmail_message_id": self.message_id,
            "status": "pending",
            "attempts": 0,
        }
        defaults.update(values)
        with self.session_factory.begin() as db:
            db.add(IngestionRun(**defaults))

    def _run(self):
        with self.session_factory() as db:
            return db.get(IngestionRun, self.message_id)

    def test_failed_run_is_not_claimed_until_retry_due(self):
        self._insert_run(
            status="failed",
            attempts=1,
            next_retry_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        self.assertFalse(_claim(self.session_factory, self.message_id))
        with self.session_factory.begin() as db:
            run = db.get(IngestionRun, self.message_id)
            run.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)

        self.assertTrue(_claim(self.session_factory, self.message_id))
        claimed = self._run()
        self.assertEqual(claimed.status, "processing")
        self.assertEqual(claimed.attempts, 2)
        self.assertIsNone(claimed.next_retry_at)

    def test_failed_fifth_attempt_moves_to_dead_letter(self):
        self._insert_run(status="processing", attempts=MAX_ATTEMPTS)

        _finish(self.session_factory, self.message_id, "failed", error="RuntimeError")

        run = self._run()
        self.assertEqual(run.status, "dead_letter")
        self.assertIsNone(run.next_retry_at)
        self.assertEqual(run.last_error, "RuntimeError")

    def test_stale_worker_claim_is_recovered(self):
        self._insert_run(
            status="processing",
            attempts=2,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=16),
        )

        self.assertTrue(_claim(self.session_factory, self.message_id))
        run = self._run()
        self.assertEqual(run.status, "processing")
        self.assertEqual(run.attempts, 3)
        self.assertGreater(run.started_at, datetime.now(timezone.utc) - timedelta(minutes=1))

    def test_stale_worker_at_attempt_limit_is_dead_lettered(self):
        self._insert_run(
            status="processing",
            attempts=MAX_ATTEMPTS,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=16),
        )

        self.assertFalse(_claim(self.session_factory, self.message_id))
        run = self._run()
        self.assertEqual(run.status, "dead_letter")
        self.assertEqual(run.attempts, MAX_ATTEMPTS)

    def test_running_the_same_ingestion_twice_creates_no_second_run(self):
        """A completed Gmail ID is skipped on the second scheduler invocation."""
        self._insert_run(status="pending")

        # First invocation claims and completes the message.
        self.assertTrue(_claim(self.session_factory, self.message_id))
        _finish(self.session_factory, self.message_id, "processed", count=2)

        first_run = self._run()
        self.assertEqual(first_run.status, "processed")
        self.assertEqual(first_run.attempts, 1)
        self.assertEqual(first_run.opportunity_count, 2)
        self.assertIsNotNone(first_run.processed_at)

        # Second invocation sees the durable completion marker and cannot claim it.
        self.assertEqual(
            _completed_ids(self.session_factory, [self.message_id]),
            {self.message_id},
        )
        self.assertFalse(_claim(self.session_factory, self.message_id))

        second_run = self._run()
        self.assertEqual(second_run.status, "processed")
        self.assertEqual(second_run.attempts, 1)
        self.assertEqual(second_run.opportunity_count, 2)

    def test_concurrent_workers_only_claim_once(self):
        self._insert_run(status="pending")

        def claim():
            return _claim(self.session_factory, self.message_id)

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: claim(), range(2)))

        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(self._run().attempts, 1)


if __name__ == "__main__":
    unittest.main()
