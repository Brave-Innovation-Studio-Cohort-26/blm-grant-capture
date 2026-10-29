from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient

from app.api import auth, opportunities
from app.db.database import get_db
from app.main import app

client = TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture(autouse=True)
def clear_dependency_overrides():
    app.dependency_overrides.clear()
    client.cookies.clear()
    yield
    app.dependency_overrides.clear()
    client.cookies.clear()


def _allow_user() -> None:
    app.dependency_overrides[auth.require_authenticated_user] = lambda: {
        "id": "user-1",
        "email": "reviewer@example.org",
    }


def test_opportunities_require_per_user_session() -> None:
    response = client.get("/api/opportunities")
    assert response.status_code == 401


def test_login_sets_http_only_session_cookies(monkeypatch) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(auth_cookie_secure=True),
    )
    monkeypatch.setattr(
        auth,
        "supabase_password_login",
        lambda *_: {
            "access_token": "access-session",
            "refresh_token": "refresh-session",
            "expires_in": 3600,
            "user": {"id": "user-1", "email": "reviewer@example.org"},
        },
    )

    response = client.post(
        "/api/auth/login",
        json={"email": "reviewer@example.org", "password": "user-password"},
    )

    assert response.status_code == 200
    assert response.json() == {"id": "user-1", "email": "reviewer@example.org"}
    cookies = response.headers.get_list("set-cookie")
    assert any("grant_access=access-session" in cookie and "HttpOnly" in cookie for cookie in cookies)
    assert any("grant_refresh=refresh-session" in cookie and "HttpOnly" in cookie for cookie in cookies)
    assert all("SameSite=strict" in cookie for cookie in cookies)
    assert all("Secure" in cookie for cookie in cookies)
    assert "access_token" not in response.text


def test_supabase_login_rejects_invalid_credentials(monkeypatch) -> None:
    def reject_login(*_args, **_kwargs):
        raise auth.AuthRejected

    monkeypatch.setattr(auth, "_auth_request", reject_login)
    response = client.post(
        "/api/auth/login",
        json={"email": "reviewer@example.org", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Email or password is incorrect."


def test_insecure_auth_cookies_are_rejected_for_remote_supabase(monkeypatch) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(
            auth_cookie_secure=False,
        ),
    )

    with pytest.raises(HTTPException) as error:
        auth._set_session_cookies(
            Response(),
            {
                "access_token": "access",
                "refresh_token": "refresh",
                "expires_in": 3600,
            },
            SimpleNamespace(url=SimpleNamespace(hostname="dashboard.example.org")),
        )

    assert error.value.status_code == 503


def test_expired_access_cookie_refreshes_session(monkeypatch) -> None:
    class FakeDatabase:
        pass

    app.dependency_overrides[get_db] = lambda: FakeDatabase()
    monkeypatch.setattr(
        opportunities.repository,
        "list_opportunities",
        lambda *_args, **_kwargs: ([], 0),
    )
    monkeypatch.setattr(auth, "_valid_user", lambda _token: None)
    monkeypatch.setattr(
        auth,
        "_refresh_session",
        lambda _token: {
            "access_token": "rotated-access",
            "refresh_token": "rotated-refresh",
            "expires_in": 3600,
            "user": {"id": "user-1", "email": "reviewer@example.org"},
        },
    )

    client.cookies.set(auth.ACCESS_COOKIE, "expired-access")
    client.cookies.set(auth.REFRESH_COOKIE, "valid-refresh")
    response = client.get("/api/opportunities")

    assert response.status_code == 200
    cookies = response.headers.get_list("set-cookie")
    assert any("grant_access=rotated-access" in cookie for cookie in cookies)
    assert any("grant_refresh=rotated-refresh" in cookie for cookie in cookies)


def test_logout_revokes_session_and_clears_cookies(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        auth,
        "_valid_user",
        lambda _token: {"id": "user-1", "email": "reviewer@example.org"},
    )
    monkeypatch.setattr(
        auth,
        "_auth_request",
        lambda path, **kwargs: calls.append((path, kwargs)) or {},
    )
    client.cookies.set(auth.ACCESS_COOKIE, "active-access")
    client.cookies.set(auth.REFRESH_COOKIE, "active-refresh")

    response = client.post("/api/auth/logout")

    assert response.status_code == 204
    assert calls == [("logout", {"access_token": "active-access"})]
    assert all("Max-Age=0" in cookie for cookie in response.headers.get_list("set-cookie"))


def test_opportunity_list_returns_live_api_shape(monkeypatch) -> None:
    class FakeDatabase:
        pass

    _allow_user()
    app.dependency_overrides[get_db] = lambda: FakeDatabase()
    monkeypatch.setattr(
        opportunities.repository,
        "list_opportunities",
        lambda *_args, **_kwargs: ([], 0),
    )
    response = client.get("/api/opportunities")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 25, "offset": 0}


def test_ingestion_runs_require_authentication() -> None:
    response = client.get("/api/ingestion-runs")
    assert response.status_code == 401


def test_ingestion_runs_expose_recent_operational_state() -> None:
    run = SimpleNamespace(
        status="failed",
        attempts=2,
        started_at=None,
        processed_at=None,
        opportunity_count=None,
        last_error="ValueError",
    )

    class FakeDatabase:
        def scalars(self, _statement):
            return [run]

    _allow_user()
    app.dependency_overrides[get_db] = lambda: FakeDatabase()
    response = client.get("/api/ingestion-runs")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "status": "failed",
                "attempts": 2,
                "started_at": None,
                "processed_at": None,
                "opportunity_count": None,
                "last_error": "ValueError",
            }
        ]
    }


def test_api_health_is_public(monkeypatch) -> None:
    class FakeDatabase:
        def execute(self, _statement):
            return 1

    app.dependency_overrides[get_db] = lambda: FakeDatabase()
    response = client.get("/api/health")
    assert response.status_code == 200
