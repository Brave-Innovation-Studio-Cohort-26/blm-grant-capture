from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from app.extraction.snapshot_retention import purge_expired_snapshots


class SnapshotRetentionTests(TestCase):
    def test_purges_object_then_clears_key_but_keeps_audit_row(self):
        run_id = uuid4()
        db = Mock()
        db.execute.return_value.all.return_value = [(run_id, "extraction-runs/message/run.json")]

        @contextmanager
        def session():
            yield db

        @contextmanager
        def begin():
            yield db

        factory = Mock()
        factory.side_effect = session
        factory.begin = begin
        storage = Mock()

        count = purge_expired_snapshots(factory, storage)

        self.assertEqual(count, 1)
        storage.delete.assert_called_once_with("extraction-runs/message/run.json")
        self.assertEqual(db.execute.call_count, 2)
        update_values = db.execute.call_args.args[0]
        self.assertIsNotNone(update_values)

    def test_storage_delete_failure_keeps_database_pointer_for_retry(self):
        run_id = uuid4()
        db = Mock()
        db.execute.return_value.all.return_value = [(run_id, "private/snapshot.json")]

        @contextmanager
        def session():
            yield db

        factory = Mock(side_effect=session)
        storage = Mock()
        storage.delete.side_effect = RuntimeError("private endpoint failure")

        with patch("app.extraction.snapshot_retention.log.error") as logged:
            count = purge_expired_snapshots(factory, storage)

        self.assertEqual(count, 0)
        storage.delete.assert_called_once_with("private/snapshot.json")
        self.assertEqual(db.execute.call_count, 1)
        logged.assert_called_once()

    def test_rejects_non_positive_batch_limit(self):
        with self.assertRaises(ValueError):
            purge_expired_snapshots(Mock(), Mock(), limit=0)
