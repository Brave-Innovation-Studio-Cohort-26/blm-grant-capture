"""The single weekly job runs the Grant Finder agent and Gmail ingestion together."""
import unittest
from unittest import mock

from app.api import cron
from app.grant_finder import agent_runs


class WeeklyRunTests(unittest.TestCase):
    def _run(self, start=None, collect=None, batch=None):
        with mock.patch.object(cron, "_grant_finder_session_factory", return_value=object()), \
             mock.patch.object(agent_runs, "start_run", **(start or {"return_value": {"status": "started"}})) as start_mock, \
             mock.patch.object(agent_runs, "collect_runs", **(collect or {"return_value": {"checked": 0}})) as collect_mock, \
             mock.patch.object(cron, "run_batch", **(batch or {"return_value": {"status": "processed"}})) as batch_mock:
            return cron.weekly_run(), start_mock, collect_mock, batch_mock

    def test_runs_every_job(self):
        result, start, collect, batch = self._run()
        start.assert_called_once()
        collect.assert_called_once()
        batch.assert_called_once()
        self.assertEqual(result["grant_finder_start"], {"status": "started"})
        self.assertEqual(result["gmail_ingestion"], {"status": "processed"})

    def test_ingestion_gets_the_remaining_time_budget(self):
        _, _, _, batch = self._run()
        budget = batch.call_args.kwargs["time_budget_seconds"]
        self.assertGreater(budget, 260)
        self.assertLessEqual(budget, cron.WEEKLY_TIME_BUDGET_SECONDS)

    def test_agent_failure_does_not_stop_email_ingestion(self):
        result, _, collect, batch = self._run(start={"side_effect": RuntimeError("boom")})
        self.assertEqual(result["grant_finder_start"]["status"], "error")
        collect.assert_called_once()
        batch.assert_called_once()

    def test_missing_agent_configuration_is_reported_not_raised(self):
        result, _, _, batch = self._run(
            start={"side_effect": agent_runs.GrantFinderNotConfigured("Set GRANT_FINDER_AGENT_ID")}
        )
        self.assertEqual(result["grant_finder_start"]["status"], "not_configured")
        batch.assert_called_once()

    def test_ingestion_failure_is_reported(self):
        result, *_ = self._run(batch={"side_effect": RuntimeError("gmail down")})
        self.assertEqual(result["gmail_ingestion"], {"status": "error", "detail": "RuntimeError"})


if __name__ == "__main__":
    unittest.main()
