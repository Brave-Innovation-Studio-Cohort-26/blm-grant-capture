"""Every application workspace save, against PostgreSQL with the production role.

Mocked sessions hid a bug where the audit log's CHECK constraints rejected all
of these saves, so this uses a real database and the grants_app role.
"""

import asyncio
import io
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest import mock

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from starlette.datastructures import UploadFile

from app.api import application_content as content
from app.api import application_workspace as workspace

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


class MemoryStorage:
    bucket = "test"

    def __init__(self):
        self.objects = {}
        self.client = self

    def put(self, key, data, content_type):
        self.objects[key] = data

    def get(self, key):
        return self.objects[key]

    def delete_object(self, Bucket, Key):
        del self.objects[Key]


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class WorkspaceSaveTests(unittest.TestCase):
    def setUp(self):
        url = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
        self.owner = create_engine(url)
        self.addCleanup(self.owner.dispose)
        engine = create_engine(url)
        self.addCleanup(engine.dispose)

        @event.listens_for(engine, "connect")
        def use_app_role(connection, _):
            connection.execute("SET ROLE grants_app")
            connection.commit()

        self.sessions = sessionmaker(engine)
        self.creator, self.admin = ({"id": str(uuid.uuid4()), "email": "t@example.org"} for _ in range(2))
        with self.owner.begin() as db:
            for user in (self.creator, self.admin):
                db.execute(
                    text("INSERT INTO grants.user_roles (user_id, role) VALUES (:id, 'admin')"), {"id": user["id"]}
                )
            self.opportunity = db.scalar(
                text("INSERT INTO grants.opportunities (title) VALUES ('Workspace test') RETURNING opportunity_id")
            )
            self.application = db.scalar(
                text(
                    "INSERT INTO grants.grant_applications (opportunity_id, application_cycle, created_by) "
                    "VALUES (:o, 2026, :u) RETURNING id"
                ),
                {"o": self.opportunity, "u": self.creator["id"]},
            )
        self.addCleanup(self.cleanup)

        storage = MemoryStorage()
        for module in (workspace, content):
            patcher = mock.patch.object(module, "worker", self.sessions)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(workspace, "get_storage", return_value=storage)
        patcher.start()
        self.addCleanup(patcher.stop)

    def cleanup(self):
        with self.owner.begin() as db:
            db.execute(text("DELETE FROM grants.application_submissions WHERE application_id = :a"), {"a": self.application})
            db.execute(text("DELETE FROM grants.grant_obligations WHERE application_id = :a"), {"a": self.application})
            db.execute(text("DELETE FROM grants.grant_applications WHERE id = :a"), {"a": self.application})
            db.execute(text("DELETE FROM grants.organization_profiles"))
            db.execute(text("DELETE FROM grants.opportunities WHERE opportunity_id = :o"), {"o": self.opportunity})

    def set_application(self, **values):
        with self.owner.begin() as db:
            for column, value in values.items():
                db.execute(
                    text(f"UPDATE grants.grant_applications SET {column} = :v WHERE id = :a"),
                    {"v": value, "a": self.application},
                )

    def upload(self, name="letter.txt"):
        file = UploadFile(io.BytesIO(b"Support letter"), filename=name)
        return asyncio.run(workspace.upload_document(self.application, self.creator, file, "letter"))["id"]

    def test_every_save_is_accepted_and_audited(self):
        app_id, user = self.application, self.creator
        workspace.save_portal(app_id, workspace.PortalBody(portal_url="https://funder.example/apply"), user)
        content.save_profile(content.ProfileBody(legal_name="Brave Like Me Foundation"), user)
        content.save_narrative(app_id, content.NarrativeBody(sections={"statement_of_need": "Need"}), user)
        workspace.save_budget(
            app_id, workspace.BudgetBody(line_items=[{"category": "Staff", "description": "", "amount": 10}]), user
        )
        workspace.delete_document(app_id, self.upload("draft.txt"), user)
        evidence = self.upload()
        package = workspace.make_package(app_id, user)["document_id"]
        workspace.add_correspondence(
            app_id, workspace.CorrespondenceBody(direction="incoming", channel="email", summary="Hello"), user
        )

        self.set_application(draft_status="internal_review")
        for decision in ("changes_requested", "approved"):
            content.submit_review(app_id, content.ReviewBody(decision=decision), self.admin)

        self.set_application(draft_status="ready_to_submit")
        workspace.record_submission(
            app_id,
            workspace.SubmissionBody(
                channel="portal",
                destination="https://funder.example/apply",
                submitted_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                attests_submitted=True,
                evidence_document_id=evidence,
                package_document_id=package,
            ),
            user,
        )

        self.set_application(awarded_amount=10, outcome="approved")
        obligation = workspace.add_obligation(app_id, workspace.ObligationBody(title="Final report"), user)["id"]
        workspace.update_obligation(
            app_id, obligation, workspace.ObligationBody(title="Final report", status="accepted"), user
        )

        with self.owner.begin() as db:
            recorded = {
                tuple(row)
                for row in db.execute(
                    text("SELECT entity_type, action FROM grants.audit_events WHERE actor_id IN (:c, :a)"),
                    {"c": self.creator["id"], "a": self.admin["id"]},
                )
            }
        self.assertEqual(
            recorded,
            {
                ("application", "portal_url_updated"),
                ("organization_profile", "updated"),
                ("application_narrative", "version_created"),
                ("application_budget", "version_created"),
                ("application_document", "upload"),
                ("application_document", "delete"),
                ("application_package", "generated"),
                ("application_correspondence", "created"),
                ("application_review", "changes_requested"),
                ("application_review", "approved"),
                ("application_submission", "submission_recorded"),
                ("application", "submitted"),
                ("grant_obligation", "created"),
                ("grant_obligation", "updated"),
            },
        )


if __name__ == "__main__":
    unittest.main()
