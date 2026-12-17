"""Grant Finder agent integration: result parsing (always) and DB flow (with TEST_DATABASE_URL)."""
from datetime import date, datetime, timedelta, timezone
import json
import os
import unittest
import uuid
from types import SimpleNamespace
from unittest import mock

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker

from app.api import grant_imports
from app.grant_finder import agent_runs
from app.grant_finder.agent_runs import extract_records, kickoff_message

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

RECORD = {
    "title": "Pediatric Family Support Fund",
    "funder": "Example Foundation",
    "support_type": "cash_grant",
    "program": "Brave Pets",
    "disposition": "Ready for review",
    "timing": "Main window",
    "official_url": "https://example.org/grants",
    "evidence_text": "Grants support children with serious illness.",
    "discovery_urls": [],
    "source_conflicts": [],
    "missing_fields": [],
    "requirements": [],
}


def _block(payload) -> str:
    return "Done. Sheet link above.\n\n```grant-finder-json\n" + json.dumps(payload) + "\n```"


class ResultParsingTests(unittest.TestCase):
    def test_reads_last_block(self):
        text = _block({"opportunities": [{"title": "old"}]}) + "\n" + _block({"opportunities": [RECORD]})
        self.assertEqual(extract_records(text), [RECORD])

    def test_missing_block_returns_none(self):
        self.assertIsNone(extract_records("I finished the Sheet."))

    def test_empty_result_is_allowed(self):
        self.assertEqual(extract_records(_block({"opportunities": []})), [])

    def test_invalid_json_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "not valid JSON"):
            extract_records("```grant-finder-json\n{not json\n```")

    def test_wrong_shape_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "list of opportunity objects"):
            extract_records(_block({"opportunities": ["x"]}))

    def test_record_limit(self):
        with self.assertRaisesRegex(ValueError, "limit"):
            extract_records(_block({"opportunities": [{"title": str(i)} for i in range(501)]}))

    def test_kickoff_names_every_import_field_and_forbids_credentials(self):
        message = kickoff_message(date(2026, 12, 14))
        for field in grant_imports.CSV_FIELDS - {"opportunity", "opportunity_title"}:
            self.assertIn(field, message)
        self.assertIn("2026-12-14", message)
        self.assertIn("Never include usernames, passwords", message)

    def test_kickoff_spells_out_the_nested_shapes(self):
        message = agent_runs.kickoff_message(date(2026, 12, 14))
        self.assertIn('{"description": "...", "evidence_text": "..."}', message)
        self.assertIn('{"field": "...", "values": ["..."], "source_urls": ["https://..."]}', message)

    def test_kickoff_limits_the_run_to_double_the_donation(self):
        message = kickoff_message(date(2026, 12, 14))
        self.assertIn("Double the Donation only", message)
        self.assertIn("Do not log in to, search or crawl GrantStation", message)

    def test_budget_is_sent_in_cents(self):
        self.assertEqual(agent_runs.budget_cents("10"), "1000")
        self.assertEqual(agent_runs.budget_cents("2.5"), "250")
        self.assertEqual(agent_runs.budget_cents("0.01"), "1")
        with self.assertRaises(ValueError):
            agent_runs.budget_cents("0")

    def test_agent_prefix_matches_import_api(self):
        self.assertEqual(agent_runs.CREATED_BY_PREFIX, grant_imports.GRANT_FINDER_AGENT_PREFIX)

    def test_start_requires_configuration(self):
        settings = SimpleNamespace(grant_finder_agent_id=None, grant_finder_environment_id="env",
                                   grant_finder_vault_id=None)
        with mock.patch.object(agent_runs, "get_settings", return_value=settings):
            with self.assertRaisesRegex(agent_runs.GrantFinderNotConfigured,
                                        "GRANT_FINDER_AGENT_ID, GRANT_FINDER_VAULT_ID"):
                agent_runs.start_run(lambda: None)


class FakeEvents:
    def __init__(self, events):
        self._events = events

    def list(self, session_id, **_):
        return list(self._events)


class FakeSessions:
    def __init__(self, status="idle", events=()):
        self.status = status
        self.events = FakeEvents(events)
        self.created = []

    def create(self, **kwargs):
        self.created.append(kwargs)
        return SimpleNamespace(id=f"sesn_test_{uuid.uuid4().hex}")

    def retrieve(self, session_id):
        return SimpleNamespace(id=session_id, status=self.status)


def fake_client(**kwargs):
    return SimpleNamespace(beta=SimpleNamespace(sessions=FakeSessions(**kwargs)))


SETTINGS = SimpleNamespace(
    grant_finder_agent_id="agent_test", grant_finder_environment_id="env_test",
    grant_finder_vault_id="vlt_test", grant_finder_budget_usd="10", grant_finder_max_run_hours=24,
)


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class PostgresGrantFinderRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.db.models import GrantFinderRun, GrantImportBatch

        cls.Run, cls.Batch = GrantFinderRun, GrantImportBatch
        cls.engine = create_engine(DATABASE_URL)
        cls.session_factory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.patch = mock.patch.object(agent_runs, "get_settings", return_value=SETTINGS)
        self.patch.start()
        self._clean()

    def tearDown(self):
        self._clean()
        self.patch.stop()

    def _clean(self):
        with self.session_factory.begin() as db:
            batch_ids = list(db.scalars(select(self.Run.import_batch_id).where(
                self.Run.session_id.like("sesn_test_%"), self.Run.import_batch_id.is_not(None))))
            db.execute(delete(self.Run).where(self.Run.session_id.like("sesn_test_%")))
            if batch_ids:
                db.execute(delete(self.Batch).where(self.Batch.id.in_(batch_ids)))

    def _start(self):
        client = fake_client()
        result = agent_runs.start_run(self.session_factory, client=client, today=date(2026, 12, 14))
        return client, result

    def test_start_creates_session_with_vault_and_budget(self):
        client, result = self._start()
        self.assertEqual(result["status"], "started")
        call = client.beta.sessions.created[0]
        self.assertEqual(call["agent"], "agent_test")
        self.assertEqual(call["environment_id"], "env_test")
        self.assertEqual(call["vault_ids"], ["vlt_test"])
        self.assertEqual(call["budget"]["max_list_cost"], {"amount": "1000", "currency": "USD"})
        self.assertEqual(call["initial_events"][0]["type"], "user.message")

    def test_start_skips_while_a_run_is_in_progress(self):
        self._start()
        client, result = self._start()
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(client.beta.sessions.created, [])

    def test_running_session_is_left_alone(self):
        _, started = self._start()
        result = agent_runs.collect_runs(self.session_factory, client=fake_client(status="running"))
        self.assertEqual(result["results"], [{"session_id": started["session_id"], "status": "running"}])

    def test_stale_running_session_is_failed(self):
        _, started = self._start()
        later = datetime.now(timezone.utc) + timedelta(hours=25)
        agent_runs.collect_runs(self.session_factory, client=fake_client(status="running"), now=later)
        with self.session_factory() as db:
            run = db.scalar(select(self.Run).where(self.Run.session_id == started["session_id"]))
        self.assertEqual(run.status, "failed")

    def test_finished_session_becomes_a_preview_with_verified_evidence(self):
        _, started = self._start()
        unverified = dict(RECORD, title="Book Program", evidence_text="Quote the agent never read.")
        events = [
            {"type": "agent.tool_result", "content": [
                {"type": "text", "text": "<p>Grants support children with   serious illness.</p>"}]},
            {"type": "agent.message", "content": [
                {"type": "text", "text": _block({"opportunities": [RECORD, unverified, {"funder": "no title"}]})}]},
            {"type": "session.status_idle", "stop_reason": {"type": "end_turn"}},
        ]
        result = agent_runs.collect_runs(self.session_factory, client=fake_client(events=events))
        self.assertEqual(result["results"][0]["status"], "imported")
        with self.session_factory() as db:
            run = db.scalar(select(self.Run).where(self.Run.session_id == started["session_id"]))
            batch = db.get(self.Batch, run.import_batch_id)
        self.assertEqual((run.accepted_count, run.rejected_count), (2, 1))
        self.assertEqual(batch.status, "preview")
        self.assertTrue(batch.created_by.startswith("grant-finder-agent:"))
        by_title = {record["title"]: record for record in batch.preview_records}
        self.assertEqual(by_title[RECORD["title"]]["evidence_text"], RECORD["evidence_text"])
        self.assertIsNone(by_title["Book Program"]["evidence_text"])
        self.assertEqual(by_title["Book Program"]["disposition"], "Verify")

    def test_session_without_results_is_failed_with_reason(self):
        _, started = self._start()
        events = [
            {"type": "agent.message", "content": [{"type": "text", "text": "Ran out of budget."}]},
            {"type": "session.status_idle", "stop_reason": {"type": "budget_reached"}},
        ]
        agent_runs.collect_runs(self.session_factory, client=fake_client(events=events))
        with self.session_factory() as db:
            run = db.scalar(select(self.Run).where(self.Run.session_id == started["session_id"]))
        self.assertEqual(run.status, "failed")
        self.assertIn("budget_reached", run.last_error)

    def test_empty_result_is_recorded_without_a_batch(self):
        _, started = self._start()
        events = [{"type": "agent.message", "content": [{"type": "text", "text": _block({"opportunities": []})}]}]
        agent_runs.collect_runs(self.session_factory, client=fake_client(events=events))
        with self.session_factory() as db:
            run = db.scalar(select(self.Run).where(self.Run.session_id == started["session_id"]))
        self.assertEqual(run.status, "no_records")
        self.assertIsNone(run.import_batch_id)


if __name__ == "__main__":
    unittest.main()
