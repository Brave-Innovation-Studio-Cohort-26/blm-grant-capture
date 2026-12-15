"""Automatic application links: answer checks, then the full flow on PostgreSQL."""

import os
import unittest
import uuid
from types import SimpleNamespace
from unittest import mock

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.api import application_workspace, applications
from app.opportunities import application_links as links

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
PAGE = "https://funder.example/apply"


class Block(SimpleNamespace):
    def model_dump(self, **_):
        return dict(self.__dict__)


def response(url=PAGE, result="application_form", evidence="Example Fund grants", opened=PAGE, stop="tool_use"):
    """What the API returns: one opened page, then the report tool call."""
    blocks = [
        Block(type="server_tool_use", id="f1", name="web_fetch", input={"url": opened}),
        Block(
            type="web_fetch_tool_result",
            tool_use_id="f1",
            content={
                "type": "web_fetch_result",
                "url": opened,
                "content": {"title": "Apply", "source": {"type": "text", "data": "Welcome to Example Fund\n grants."}},
            },
        ),
    ]
    if stop == "tool_use":
        report = {"result": result, "url": url, "evidence": evidence, "reason": "Because."}
        blocks.append(Block(type="tool_use", id="r1", name="report_application_link", input=report))
    return SimpleNamespace(content=blocks, stop_reason=stop, usage=SimpleNamespace(input_tokens=1, output_tokens=1))


def client(*responses):
    fake = mock.Mock()
    fake.messages.create.side_effect = list(responses)
    return fake


GRANT = links.Grant(1, "Example grant", "Example Fund")


class LookUpTests(unittest.TestCase):
    def look_up(self, **kwargs):
        return links.look_up(client(response(**kwargs)), GRANT)

    def test_confirmed_page_is_accepted(self):
        link = self.look_up(url=PAGE + "/#start")
        self.assertEqual((link.status, link.kind), ("found", "application_form"))

    def test_unconfirmed_answers_are_not_used(self):
        cases = {
            "page never opened": {"url": "https://funder.example/other"},
            "quote not on page": {"evidence": "A different foundation"},
            "no quote": {"evidence": None},
            "http": {"url": "http://funder.example/apply", "opened": "http://funder.example/apply"},
            "blocked site": {"url": "https://www.grantstation.com/x", "opened": "https://www.grantstation.com/x"},
            "model unsure": {"result": "not_found", "url": None},
        }
        for label, kwargs in cases.items():
            with self.subTest(label):
                link = self.look_up(**kwargs)
                self.assertEqual((link.status, link.url), ("not_found", None))

    def test_failed_fetch_is_not_an_opened_page(self):
        reply = response()
        reply.content[1].content = {"type": "web_fetch_tool_result_error", "error_code": "url_not_accessible"}
        self.assertEqual(links.look_up(client(reply), GRANT).status, "not_found")

    def test_paused_search_is_continued(self):
        fake = client(response(stop="pause_turn"), response())
        self.assertEqual(links.look_up(fake, GRANT).status, "found")
        self.assertEqual(fake.messages.create.call_count, 2)

    def test_no_answer_is_an_error(self):
        self.assertEqual(links.look_up(client(response(stop="end_turn")), GRANT).status, "error")

    def test_unsafe_urls_are_rejected(self):
        for url in (None, "", "javascript:alert(1)", "https://user:pw@funder.example", "https://localhost", "https://[bad"):
            with self.subTest(url):
                self.assertIsNone(links.usable_url(url))


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class FindLinksTests(unittest.TestCase):
    def setUp(self):
        url = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
        self.owner, engine = create_engine(url), create_engine(url)
        self.addCleanup(self.owner.dispose)
        self.addCleanup(engine.dispose)

        @event.listens_for(engine, "connect")
        def use_app_role(connection, _):
            connection.execute("SET ROLE grants_app")
            connection.commit()

        self.sessions = sessionmaker(engine)
        self.user = {"id": str(uuid.uuid4()), "email": "t@example.org"}
        self.run_sql("INSERT INTO grants.user_roles (user_id, role) VALUES (:id, 'admin')", id=self.user["id"])
        self.cleanup()
        self.addCleanup(self.cleanup)
        self.grant = self.add_grant("Link test")

    def cleanup(self):
        self.run_sql(
            "DELETE FROM grants.grant_applications WHERE opportunity_id IN "
            "(SELECT opportunity_id FROM grants.opportunities WHERE title LIKE 'Link test%')"
        )
        self.run_sql("DELETE FROM grants.opportunities WHERE title LIKE 'Link test%'")

    def run_sql(self, sql, **values):
        with self.owner.begin() as db:
            result = db.execute(text(sql), values)
            return result.mappings().all() if result.returns_rows else None

    def add_grant(self, title, **columns):
        columns = {"title": title, **columns}
        names = ", ".join(columns)
        values = ", ".join(f":{name}" for name in columns)
        return self.run_sql(
            f"INSERT INTO grants.opportunities ({names}) VALUES ({values}) RETURNING opportunity_id", **columns
        )[0]["opportunity_id"]

    def add_application(self, cycle=2026):
        with mock.patch.object(applications, "_worker", self.sessions):
            return applications.create_application(
                self.grant, applications.ApplicationCreate(application_cycle=cycle), self.user
            )["id"]

    def application(self, application_id):
        return self.run_sql("SELECT * FROM grants.grant_applications WHERE id = :id", id=application_id)[0]

    def opportunity(self):
        return self.run_sql("SELECT * FROM grants.opportunities WHERE opportunity_id = :id", id=self.grant)[0]

    def find(self, *responses):
        fake = client(*responses)
        return links.find_links(self.sessions, client=fake), fake

    def test_link_reaches_existing_and_new_applications(self):
        existing = self.add_application()
        result, _ = self.find(response())
        self.assertEqual((result["checked"], result["found"]), (1, 1))
        for application_id in (existing, self.add_application(2027)):
            row = self.application(application_id)
            self.assertEqual((row["portal_url"], row["portal_url_source"]), (PAGE, "automatic"))

    def test_manual_link_is_never_replaced(self):
        application_id = self.add_application()
        with mock.patch.object(application_workspace, "worker", self.sessions):
            application_workspace.save_portal(
                application_id, application_workspace.PortalBody(portal_url="https://typed.example/a"), self.user
            )
        self.find(response())
        self.assertEqual(self.application(application_id)["portal_url"], "https://typed.example/a")

    def test_each_grant_is_searched_once(self):
        self.find(response(result="not_found", url=None))
        self.assertEqual(self.opportunity()["application_url_status"], "not_found")
        result, fake = self.find()
        self.assertEqual(result["checked"], 0)
        fake.messages.create.assert_not_called()

    def test_failed_lookup_is_recorded_and_retried_a_day_later(self):
        result, _ = self.find(RuntimeError("down"))
        self.assertEqual(result["error"], 1)
        self.assertEqual(self.find()[0]["checked"], 0)
        self.run_sql(
            "UPDATE grants.opportunities SET application_url_checked_at = now() - interval '2 days' "
            "WHERE opportunity_id = :id",
            id=self.grant,
        )
        self.assertEqual(self.find(response())[0]["found"], 1)

    def test_closed_grants_are_skipped(self):
        self.run_sql("UPDATE grants.opportunities SET status = 'expired' WHERE opportunity_id = :id", id=self.grant)
        self.add_grant("Link test rejected", status="rejected")
        self.add_grant("Link test past", deadline="2020-01-01")
        self.assertEqual(self.find()[0]["checked"], 0)

    def test_grant_finder_page_is_used_until_the_search_improves_it(self):
        application_id = self.add_application()
        with self.sessions() as db:
            row = db.get(links.Opportunity, self.grant)
            links.use_official_url(db, row, "https://funder.example/")
            db.commit()
        self.assertEqual(self.application(application_id)["portal_url"], "https://funder.example/")
        self.find(response())
        self.assertEqual(self.application(application_id)["portal_url"], PAGE)

    def test_out_of_time_grants_are_left_for_the_next_run(self):
        with mock.patch.object(links, "START_BUDGET_SECONDS", -1):
            result, _ = self.find()
        self.assertEqual((result["checked"], result["postponed"]), (0, 1))
        self.assertIsNone(self.opportunity()["application_url_status"])


if __name__ == "__main__":
    unittest.main()
