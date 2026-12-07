"""Backend regression tests for authorization, export, auth, and application reads."""

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import csv
import io
import uuid
from contextlib import contextmanager

from fastapi import HTTPException, Response
from starlette.requests import Request
from sqlalchemy.dialects import postgresql

from app.api import applications, auth, opportunities, pipeline as pipeline_api
from app.db.models import AuditEvent
from app.opportunities import repository
from app.pipeline import csv_export, rules


def _request(*, hostname="localhost", cookie=None) -> Request:
    headers = []
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": "/api/auth",
            "raw_path": b"/api/auth",
            "query_string": b"",
            "headers": headers,
            "server": (hostname, 443),
            "client": ("127.0.0.1", 12345),
        }
    )


class PipelineAuthorizationTests(unittest.TestCase):
    def test_role_hierarchy_enforces_write_and_review_boundaries(self):
        self.assertFalse(rules.has_role("viewer", "contributor"))
        self.assertTrue(rules.has_role("contributor", "contributor"))
        self.assertFalse(rules.has_role("contributor", "grant_writer"))
        self.assertTrue(rules.has_role("grant_writer", "grant_writer"))
        self.assertFalse(rules.has_role("grant_writer", "admin"))
        self.assertEqual(rules.effective_role(None), "viewer")
        self.assertEqual(rules.effective_role("unrecognized"), "viewer")

    def test_only_grant_writer_can_confirm_fit(self):
        grant = {"stage": 0, "outcome": "pending"}
        with self.assertRaises(rules.GateError) as raised:
            rules.plan_transition(grant, 1, {"confirm_fit": True}, "contributor")
        self.assertEqual(raised.exception.code, "forbidden")
        self.assertEqual(
            rules.plan_transition(grant, 1, {"confirm_fit": True}, "grant_writer"),
            {"stage": 1, "reviewed": True},
        )

    def test_qualification_requires_all_verified_fields(self):
        grant = {"stage": 1, "outcome": "pending"}
        with self.assertRaises(rules.GateError) as raised:
            rules.plan_transition(grant, 2, {}, "grant_writer")
        self.assertEqual(raised.exception.code, "gate_not_met")
        self.assertEqual(
            set(raised.exception.fields),
            {"timeline", "decision_process", "award_amount", "deadline", "confirmed"},
        )
        plan = rules.plan_transition(
            grant,
            2,
            {
                "timeline": "Fall",
                "decision_process": "Panel review",
                "award_amount": "12000",
                "deadline": "2026-12-01",
                "confirmed": True,
            },
            "grant_writer",
        )
        self.assertTrue(plan["qualified"])
        self.assertEqual(plan["award_amount"], Decimal("12000.00"))
        self.assertEqual(plan["deadline"], date(2026, 12, 1))

    def test_transition_cannot_skip_stages_or_advance_lost_grant(self):
        with self.assertRaises(rules.GateError):
            rules.plan_transition({"stage": 0, "outcome": "pending"}, 2, {}, "admin")
        with self.assertRaises(rules.GateError):
            rules.plan_transition({"stage": 2, "outcome": "lost"}, 3, {}, "admin")

    def _invoke_role_update(
        self,
        actor_id: uuid.UUID,
        role: str | None,
        target_id: uuid.UUID,
        *,
        aal: str = "aal2",
        new_role: str | None = "viewer",
        current_role: str | None = None,
    ):
        db = Mock()
        db.get.return_value = (
            SimpleNamespace(role=current_role, user_id=target_id)
            if current_role is not None
            else None
        )

        @contextmanager
        def worker():
            yield db

        with (
            patch.object(pipeline_api, "_worker", worker),
            patch.object(pipeline_api, "_role", return_value=role),
        ):
            result = pipeline_api.set_role(
                pipeline_api.RoleRequest(user_id=target_id, role=new_role),
                {"id": str(actor_id), "aal": aal},
            )
        return result, db

    def test_only_admin_can_manage_user_roles(self):
        for role in ("viewer", "contributor", "grant_writer", None, "unknown"):
            with self.subTest(role=role), self.assertRaises(HTTPException) as raised:
                self._invoke_role_update(
                    uuid.UUID("11111111-1111-4111-8111-111111111111"),
                    role,
                    uuid.UUID("22222222-2222-4222-8222-222222222222"),
                    aal="aal2",
                )
            self.assertEqual(raised.exception.status_code, 403)

    def test_admin_requires_aal2_to_manage_roles(self):
        admin_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        with self.assertRaises(HTTPException) as raised:
            self._invoke_role_update(
                admin_id,
                "admin",
                uuid.UUID("22222222-2222-4222-8222-222222222222"),
                aal="aal1",
            )
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(raised.exception.detail["code"], "mfa_required")

    def test_role_listing_requires_aal2_and_succeeds_after_verification(self):
        admin_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        db = Mock()
        db.scalars.return_value.all.return_value = []
        with patch.object(pipeline_api, "_role", return_value="admin"):
            with self.assertRaises(HTTPException) as raised:
                pipeline_api.list_roles({"id": str(admin_id), "aal": "aal1"}, db)
            self.assertEqual(raised.exception.status_code, 403)
            self.assertEqual(
                pipeline_api.list_roles({"id": str(admin_id), "aal": "aal2"}, db),
                {"items": []},
            )

    def test_aal2_admin_role_change_is_audited(self):
        _, db = self._invoke_role_update(
            uuid.UUID("11111111-1111-4111-8111-111111111111"),
            "admin",
            uuid.UUID("22222222-2222-4222-8222-222222222222"),
        )
        self.assertEqual(db.commit.call_count, 1)
        audit_event = next(
            event for (event,), _ in db.add.call_args_list
            if isinstance(event, AuditEvent)
        )
        self.assertEqual(audit_event.entity_type, "user_role")
        self.assertEqual(audit_event.action, "role_created")
        self.assertEqual(audit_event.after_state["role"], "viewer")

    def test_role_update_and_removal_are_audited(self):
        actor_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        target_id = uuid.UUID("22222222-2222-4222-8222-222222222222")
        for new_role, action in (("grant_writer", "role_updated"), (None, "role_removed")):
            with self.subTest(action=action):
                _, db = self._invoke_role_update(
                    actor_id,
                    "admin",
                    target_id,
                    new_role=new_role,
                    current_role="contributor",
                )
                audit_event = next(
                    event for (event,), _ in db.add.call_args_list
                    if isinstance(event, AuditEvent)
                )
                self.assertEqual(audit_event.action, action)
                self.assertEqual(audit_event.before_state["role"], "contributor")
                if new_role is None:
                    self.assertIsNone(audit_event.after_state)
                else:
                    self.assertEqual(audit_event.after_state["role"], new_role)

    def test_final_admin_cannot_be_demoted(self):
        admin_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        target_id = uuid.UUID("22222222-2222-4222-8222-222222222222")
        db = Mock()
        db.get.return_value = SimpleNamespace(role="admin", user_id=target_id)
        db.scalar.return_value = 1

        @contextmanager
        def worker():
            yield db

        with (
            patch.object(pipeline_api, "_worker", worker),
            patch.object(pipeline_api, "_role", return_value="admin"),
            self.assertRaises(HTTPException) as raised,
        ):
            pipeline_api.set_role(
                pipeline_api.RoleRequest(user_id=target_id, role="viewer"),
                {"id": str(admin_id), "aal": "aal2"},
            )
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(raised.exception.detail["code"], "last_admin")
        db.commit.assert_not_called()

    def test_admin_cannot_remove_own_access(self):
        admin_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        db = Mock()

        @contextmanager
        def worker():
            yield db

        with (
            patch.object(pipeline_api, "_worker", worker),
            patch.object(pipeline_api, "_role", return_value="admin"),
            self.assertRaises(HTTPException) as raised,
        ):
            pipeline_api.set_role(
                pipeline_api.RoleRequest(user_id=admin_id, role="viewer"),
                {"id": str(admin_id), "aal": "aal2"},
            )
        self.assertEqual(raised.exception.status_code, 422)
        db.commit.assert_not_called()


class CsvExportTests(unittest.TestCase):
    def test_formula_prefixes_are_neutralized_and_cells_are_quoted(self):
        values = ("=1+1", "+SUM(A1:A2)", "-1+2", "@cmd", "\tformula", "\rformula")
        rows = csv_export.build_csv(
            [
                {
                    "title": value,
                    "funder": None,
                    "program": "General/Other",
                    "award_amount": Decimal("100.00"),
                    "stage": 0,
                    "outcome": "pending",
                    "deadline": None,
                    "cycle": None,
                    "timeline": None,
                    "decision_process": None,
                    "notes": None,
                }
                for value in values
            ]
        )
        parsed = list(csv.reader(io.StringIO(rows)))
        self.assertEqual([row[0] for row in parsed[1:]], ["'" + value for value in values])
        self.assertTrue(rows.startswith('"name","funder"'))


class ApplicationsListTests(unittest.TestCase):
    def test_page_and_page_size_are_mapped_to_offset_and_limit(self):
        db = Mock()
        with patch.object(applications, "_read_items", return_value=(70, [{"id": 61}])) as read:
            result = applications.list_applications(
                {},
                opportunity_id=None,
                cycle=None,
                limit=10,
                offset=3,
                page=4,
                page_size=20,
                db=db,
            )

        self.assertEqual(result, {"items": [{"id": 61}], "total": 70, "limit": 20, "offset": 60})
        self.assertEqual(
            read.call_args.kwargs,
            {
                "opportunity_id": None,
                "cycle": None,
                "start_date": None,
                "end_date": None,
                "limit": 20,
                "offset": 60,
            },
        )

    def test_invalid_date_range_is_rejected_before_database_read(self):
        db = Mock()
        with self.assertRaises(HTTPException) as raised:
            applications.list_applications(
                {},
                start_date=date(2026, 12, 2),
                end_date=date(2026, 12, 1),
                db=db,
            )
        self.assertEqual(raised.exception.status_code, 422)
        db.assert_not_called()

    def test_receipt_and_history_queries_are_batched_for_page(self):
        now = datetime(2026, 11, 13, tzinfo=timezone.utc)
        records = [
            (
                SimpleNamespace(
                    id=index,
                    opportunity_id=index,
                    application_cycle=2026,
                    draft_status="submitted",
                    outcome="approved",
                    requested_amount=Decimal("1000.00"),
                    awarded_amount=Decimal("900.00"),
                    submitted_at=None,
                    decision_at=None,
                    created_at=now,
                ),
                f"Grant {index}",
                "Funder",
                "General/Other",
            )
            for index in range(1, 26)
        ]
        receipt_rows = [
            SimpleNamespace(
                id=index,
                application_id=index,
                amount=Decimal("100.00"),
                received_on=date(2026, 11, 1),
                note=None,
            )
            for index in range(1, 26)
        ]
        history_rows = [
            SimpleNamespace(
                application_id=index,
                field="outcome",
                from_value="pending",
                to_value="approved",
                actor_email="reviewer@example.org",
                at=now,
            )
            for index in range(1, 26)
        ]
        record_result = Mock()
        record_result.all.return_value = records
        receipt_result = Mock()
        receipt_result.scalars.return_value.all.return_value = receipt_rows
        history_result = Mock()
        history_result.scalars.return_value.all.return_value = history_rows
        db = Mock()
        db.scalar.return_value = 150
        db.execute.side_effect = [record_result, receipt_result, history_result]

        total, items = applications._read_items(db, limit=25, offset=50)

        self.assertEqual(total, 150)
        self.assertEqual(len(items), 25)
        self.assertEqual(db.execute.call_count, 3)
        self.assertEqual(db.scalar.call_count, 1)
        self.assertEqual(items[0]["received_total"], Decimal("100.00"))
        self.assertEqual(items[0]["outstanding_amount"], Decimal("800.00"))
        self.assertEqual(len(items[0]["receipts"]), 1)
        self.assertEqual(len(items[0]["history"]), 1)

    def test_empty_page_preserves_total_without_loading_receipts_or_history(self):
        result = Mock()
        result.all.return_value = []
        db = Mock()
        db.scalar.return_value = 40
        db.execute.return_value = result

        total, items = applications._read_items(db, limit=25, offset=50)

        self.assertEqual((total, items), (40, []))
        db.execute.assert_called_once()


class OpportunityStageFilterTests(unittest.TestCase):
    def test_pipeline_stage_filter_is_forwarded_to_repository(self):
        db = Mock()
        with patch.object(opportunities.repository, "list_opportunities", return_value=([], 0)) as read:
            response = opportunities.list_opportunities(
                {},
                search=None,
                status=None,
                stage=5,
                limit=25,
                offset=0,
                db=db,
            )

        self.assertEqual(response.total, 0)
        self.assertEqual(read.call_args.kwargs["stage"], 5)

    def test_repository_applies_stage_filter_to_database_query(self):
        db = Mock()
        db.scalar.return_value = 1
        db.scalars.return_value = [SimpleNamespace(opportunity_id=1)]

        items, total = repository.list_opportunities(db, stage=5)

        self.assertEqual((len(items), total), (1, 1))
        query = db.scalars.call_args.args[0]
        compiled = query.compile(dialect=postgresql.dialect())
        self.assertIn("grants.opportunities.stage =", str(compiled))
        self.assertIn(5, compiled.params.values())


class AuthSessionTests(unittest.TestCase):
    def test_session_cookies_are_http_only_strict_and_path_scoped(self):
        response = Response()
        settings = SimpleNamespace(auth_cookie_secure=True)

        with patch.object(auth, "get_settings", return_value=settings):
            auth._set_session_cookies(
                response,
                {"access_token": "access", "refresh_token": "refresh", "expires_in": 3600},
                _request(),
            )

        cookies = response.headers.getlist("set-cookie")
        self.assertEqual(len(cookies), 2)
        for cookie in cookies:
            self.assertIn("HttpOnly", cookie)
            self.assertIn("SameSite=strict", cookie)
            self.assertIn("Path=/api", cookie)
            self.assertIn("Secure", cookie)
        self.assertIn("Max-Age=3600", cookies[0])

    def test_secure_cookies_are_required_for_nonlocal_hosts(self):
        response = Response()
        with (
            patch.object(auth, "get_settings", return_value=SimpleNamespace(auth_cookie_secure=False)),
            self.assertRaises(HTTPException) as raised,
        ):
            auth._set_session_cookies(
                response,
                {"access_token": "access", "refresh_token": "refresh"},
                _request(hostname="dashboard.example.org"),
            )
        self.assertEqual(raised.exception.status_code, 503)

    def test_expired_access_session_refreshes_and_reissues_cookies(self):
        request = _request(cookie=f"{auth.ACCESS_COOKIE}=expired; {auth.REFRESH_COOKIE}=refresh")
        response = Response()
        session = {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "user": {"id": "user-1", "email": "user@example.org"},
        }
        with (
            patch.object(auth, "_valid_user", return_value=None),
            patch.object(auth, "_refresh_session", return_value=session),
            patch.object(auth, "_set_session_cookies") as set_cookies,
        ):
            result = auth.require_authenticated_user(request, response)

        self.assertEqual(result, session["user"])
        self.assertEqual(request.state.access_token, "new-access")
        set_cookies.assert_called_once_with(response, session, request)

    def test_missing_and_expired_sessions_are_rejected(self):
        with (
            patch.object(auth, "_valid_user", return_value=None),
            patch.object(auth, "_refresh_session", return_value=None),
            self.assertRaises(HTTPException) as raised,
        ):
            auth.require_authenticated_user(_request(), Response())
        self.assertEqual(raised.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
