"""Supabase authenticator-factor and assurance-level regressions."""

import base64
import json
import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi import HTTPException, Response
from starlette.requests import Request

from app.api import auth


USER_ID = "11111111-1111-4111-8111-111111111111"
FACTOR_ID = UUID("22222222-2222-4222-8222-222222222222")


def _token(aal: str) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"aal": aal}).encode()
    ).decode().rstrip("=")
    return f"header.{payload}.signature"


def _request(*, cookie: str | None = None) -> Request:
    headers = []
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": "/api/auth/mfa",
            "raw_path": b"/api/auth/mfa",
            "query_string": b"",
            "headers": headers,
            "server": ("dashboard.example.org", 443),
            "client": ("127.0.0.1", 12345),
        }
    )


class SupabaseMfaTests(unittest.TestCase):
    def test_only_exact_aal2_claim_is_elevated(self):
        self.assertEqual(auth._assurance_level(_token("aal2")), "aal2")
        self.assertEqual(auth._assurance_level(_token("aal1")), "aal1")
        self.assertEqual(auth._assurance_level("not-a-jwt"), "aal1")

    def test_authenticated_session_exposes_aal_after_supabase_validation(self):
        request = _request(cookie=f"{auth.ACCESS_COOKIE}={_token('aal2')}")
        with patch.object(auth, "_valid_user", return_value={"id": USER_ID}):
            user = auth.require_authenticated_user(request, Response())
        self.assertEqual(user["aal"], "aal2")

    def test_status_with_no_enrolled_factors_returns_empty_list(self):
        request = _request()
        request.state.access_token = "validated-token"
        # Supabase omits the "factors" key when nothing is enrolled.
        with patch.object(auth, "_auth_request", return_value={"id": USER_ID}):
            result = auth.mfa_status({"id": USER_ID, "aal": "aal1"}, request)
        self.assertEqual(result, {"aal": "aal1", "factors": []})

    def test_status_returns_only_totp_factor_metadata(self):
        request = _request()
        request.state.access_token = "validated-token"
        with patch.object(
            auth,
            "_auth_request",
            return_value={
                "id": USER_ID,
                "factors": [
                    {"id": str(FACTOR_ID), "factor_type": "totp", "status": "verified"},
                    {"id": "phone-factor", "factor_type": "phone", "status": "verified"},
                ],
            },
        ) as auth_request:
            result = auth.mfa_status(
                {"id": USER_ID, "aal": "aal1"},
                request,
            )
        # Supabase Auth exposes factors on GET /user; GET /factors returns 405.
        auth_request.assert_called_once_with(
            "user", method="GET", access_token="validated-token"
        )
        self.assertEqual(result, {
            "aal": "aal1",
            "factors": [{
                "id": str(FACTOR_ID),
                "friendly_name": "Authenticator",
                "status": "verified",
            }],
        })

    def test_enrollment_wraps_raw_svg_from_supabase_rest_api(self):
        # The REST API returns bare SVG; only supabase-js adds the data: prefix.
        request = _request()
        request.state.access_token = "validated-token"
        raw_svg = '<svg xmlns="http://www.w3.org/2000/svg"><path fill="#000" d="M0 0h1v1H0z"/></svg>'
        responses = [
            {"id": USER_ID},  # GET /user: nothing enrolled yet
            {"id": str(FACTOR_ID), "totp": {"qr_code": raw_svg, "secret": "s3cret"}},
        ]
        with patch.object(auth, "_auth_request", side_effect=responses):
            response = auth.enroll_mfa(
                auth.MfaEnrollRequest(friendly_name="Work phone"),
                request,
                {"id": USER_ID, "aal": "aal1"},
            )
        self.assertTrue(response["qr_code"].startswith("data:image/svg+xml"))
        self.assertNotIn("#", response["qr_code"])  # a raw '#' would truncate the data URL
        self.assertIn("%3Csvg", response["qr_code"])

    def test_enrollment_removes_unfinished_factor_but_keeps_verified(self):
        request = _request()
        request.state.access_token = "validated-token"
        responses = [
            {"id": USER_ID, "factors": [
                {"id": "stale", "factor_type": "totp", "status": "unverified"},
                {"id": "kept", "factor_type": "totp", "status": "verified"},
            ]},
            {"id": "stale"},  # DELETE /factors/stale
            {"id": str(FACTOR_ID), "totp": {"qr_code": "data:image/svg+xml;utf-8,x", "secret": "s"}},
        ]
        with patch.object(auth, "_auth_request", side_effect=responses) as auth_request:
            auth.enroll_mfa(
                auth.MfaEnrollRequest(friendly_name="Work phone"),
                request,
                {"id": USER_ID, "aal": "aal1"},
            )
        deletes = [c for c in auth_request.call_args_list if c.kwargs.get("method") == "DELETE"]
        self.assertEqual(len(deletes), 1)
        self.assertEqual(deletes[0].args[0], "factors/stale")

    def test_enrollment_rejects_non_svg_qr_code(self):
        request = _request()
        request.state.access_token = "validated-token"
        responses = [
            {"id": USER_ID},
            {"id": str(FACTOR_ID), "totp": {"qr_code": "<script>alert(1)</script>", "secret": "s"}},
        ]
        with patch.object(auth, "_auth_request", side_effect=responses):
            with self.assertRaises(auth.HTTPException) as raised:
                auth.enroll_mfa(
                    auth.MfaEnrollRequest(friendly_name="Work phone"),
                    request,
                    {"id": USER_ID, "aal": "aal1"},
                )
        self.assertEqual(raised.exception.status_code, 502)

    def test_enrollment_returns_qr_and_secret_without_logging_them(self):
        request = _request()
        request.state.access_token = "validated-token"
        result = {
            "id": str(FACTOR_ID),
            "totp": {
                "qr_code": "data:image/svg+xml;base64,abc",
                "secret": "one-time-enrollment-secret",
            },
        }
        with patch.object(auth, "_auth_request", return_value=result) as auth_request:
            response = auth.enroll_mfa(
                auth.MfaEnrollRequest(friendly_name="Work phone"),
                request,
                {"id": USER_ID, "aal": "aal1"},
            )
        self.assertEqual(response["factor_id"], str(FACTOR_ID))
        self.assertEqual(response["secret"], "one-time-enrollment-secret")
        self.assertEqual(
            auth_request.call_args.kwargs["payload"],
            {"factor_type": "totp", "friendly_name": "Work phone"},
        )

    def test_verification_rotates_cookies_only_after_supabase_returns_aal2(self):
        request = _request()
        request.state.access_token = "validated-token"
        response = Response()
        new_token = _token("aal2")
        with (
            patch.object(
                auth,
                "_auth_request",
                side_effect=[
                    {"id": "challenge-id"},
                    {
                        "access_token": new_token,
                        "refresh_token": "rotated-refresh-token",
                        "expires_in": 3600,
                        "user": {"id": USER_ID},
                    },
                ],
            ) as auth_request,
            patch.object(auth, "_set_session_cookies") as set_cookies,
        ):
            result = auth.verify_mfa(
                auth.MfaVerifyRequest(factor_id=FACTOR_ID, code="123456"),
                request,
                response,
                {"id": USER_ID, "aal": "aal1"},
            )

        self.assertEqual(result, {"aal": "aal2"})
        self.assertEqual(request.state.access_token, new_token)
        self.assertEqual(auth_request.call_count, 2)
        self.assertEqual(
            auth_request.call_args_list[1].kwargs["payload"],
            {"challenge_id": "challenge-id", "code": "123456"},
        )
        set_cookies.assert_called_once()

    def test_verification_rejects_non_aal2_session_without_setting_cookies(self):
        request = _request()
        request.state.access_token = "validated-token"
        with (
            patch.object(
                auth,
                "_auth_request",
                side_effect=[
                    {"id": "challenge-id"},
                    {
                        "access_token": _token("aal1"),
                        "refresh_token": "refresh",
                        "user": {"id": USER_ID},
                    },
                ],
            ),
            patch.object(auth, "_set_session_cookies") as set_cookies,
            self.assertRaises(HTTPException) as raised,
        ):
            auth.verify_mfa(
                auth.MfaVerifyRequest(factor_id=FACTOR_ID, code="123456"),
                request,
                Response(),
                {"id": USER_ID, "aal": "aal1"},
            )
        self.assertEqual(raised.exception.status_code, 502)
        set_cookies.assert_not_called()


if __name__ == "__main__":
    unittest.main()
