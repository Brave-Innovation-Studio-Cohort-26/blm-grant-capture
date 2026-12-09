"""Setting a password from Supabase invite/recovery links, and reset requests."""

import base64
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException, Response
from pydantic import ValidationError
from starlette.requests import Request

from app.api import auth


USER_ID = "11111111-1111-4111-8111-111111111111"
LINK_ACCESS_TOKEN = "link-access-token-from-invite-email-0123456789"


def _token(aal: str) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"aal": aal}).encode()).decode().rstrip("=")
    return f"header.{payload}.signature"


def _request() -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": "/api/auth/password/accept",
            "raw_path": b"/api/auth/password/accept",
            "query_string": b"",
            "headers": [],
            "server": ("dashboard.example.org", 443),
            "client": ("203.0.113.10", 50000),
        }
    )


def _accept_body(password: str = "a-long-new-password") -> auth.PasswordAcceptRequest:
    return auth.PasswordAcceptRequest(
        access_token=LINK_ACCESS_TOKEN,
        refresh_token="link-refresh-token",
        password=password,
    )


class AcceptPasswordTests(unittest.TestCase):
    def test_sets_password_with_link_token_then_signs_in_normally(self):
        session = {
            "access_token": _token("aal1"),
            "refresh_token": "fresh-refresh-token",
            "expires_in": 3600,
            "user": {"id": USER_ID, "email": "new.person@example.org"},
        }
        response = Response()
        with patch.object(
            auth, "_auth_request", return_value={"id": USER_ID, "email": "new.person@example.org"}
        ) as auth_request, patch.object(
            auth, "supabase_password_login", return_value=session
        ) as password_login:
            result = auth.accept_password(_accept_body(), _request(), response)

        # The password is set with the one-time token from the email link...
        auth_request.assert_called_once_with(
            "user",
            method="PUT",
            payload={"password": "a-long-new-password"},
            access_token=LINK_ACCESS_TOKEN,
        )
        # ...and the browser session comes from a normal password sign-in.
        password_login.assert_called_once_with("new.person@example.org", "a-long-new-password")
        self.assertEqual(result.id, USER_ID)
        cookies = response.headers.getlist("set-cookie")
        self.assertTrue(any(c.startswith(f"{auth.ACCESS_COOKIE}=") for c in cookies))
        self.assertFalse(any(LINK_ACCESS_TOKEN in c for c in cookies))

    def test_expired_or_used_link_is_rejected_without_setting_cookies(self):
        response = Response()
        with patch.object(auth, "_auth_request", side_effect=auth.AuthRejected), patch.object(
            auth, "supabase_password_login"
        ) as password_login:
            with self.assertRaises(HTTPException) as raised:
                auth.accept_password(_accept_body(), _request(), response)
        self.assertEqual(raised.exception.status_code, 400)
        password_login.assert_not_called()
        self.assertEqual(response.headers.getlist("set-cookie"), [])

    def test_missing_email_in_supabase_response_is_an_upstream_error(self):
        with patch.object(auth, "_auth_request", return_value={"id": USER_ID}):
            with self.assertRaises(HTTPException) as raised:
                auth.accept_password(_accept_body(), _request(), Response())
        self.assertEqual(raised.exception.status_code, 502)

    def test_short_passwords_are_refused_before_calling_supabase(self):
        with self.assertRaises(ValidationError):
            _accept_body(password="short")


class RecoverPasswordTests(unittest.TestCase):
    def test_requests_reset_email_from_supabase(self):
        with patch.object(auth, "_auth_request", return_value={}) as auth_request:
            result = auth.recover_password(auth.PasswordRecoverRequest(email=" person@example.org "))
        auth_request.assert_called_once_with("recover", payload={"email": "person@example.org"})
        self.assertIn("reset link", result["status"])

    def test_unknown_or_rejected_email_gets_the_same_answer(self):
        with patch.object(auth, "_auth_request", return_value={}):
            known = auth.recover_password(auth.PasswordRecoverRequest(email="a@example.org"))
        with patch.object(auth, "_auth_request", side_effect=auth.AuthRejected):
            rejected = auth.recover_password(auth.PasswordRecoverRequest(email="b@example.org"))
        self.assertEqual(known, rejected)


if __name__ == "__main__":
    unittest.main()
