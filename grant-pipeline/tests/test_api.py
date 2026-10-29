from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import opportunities
from app.api import auth
from app.db.database import get_db
from app.main import app

TEST_AUTH_HEADERS = {"Authorization": "Bearer test-api-access-token-with-at-least-32-characters"}


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: object()
    with TestClient(app, headers=TEST_AUTH_HEADERS) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_list_opportunities_filters_and_paginates(client, monkeypatch):
    calls = {}

    def list_opportunities(db, **kwargs):
        calls.update(kwargs)
        return [], 0

    monkeypatch.setattr(opportunities.repository, "list_opportunities", list_opportunities)

    response = client.get(
        "/api/opportunities",
        params={
            "search": "  Books ",
            "status": "needs_review",
            "limit": 10,
            "offset": 20,
        },
    )

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 10, "offset": 20}
    assert calls == {
        "status": "needs_review",
        "search": "Books",
        "limit": 10,
        "offset": 20,
    }


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"offset": -1}, {"status": "unknown"}, {"search": "x" * 201}],
)
def test_list_opportunities_rejects_invalid_query_params(client, params):
    response = client.get("/api/opportunities", params=params)

    assert response.status_code == 422


def test_get_opportunity_returns_nested_public_details(client, monkeypatch):
    now = datetime.now(timezone.utc)
    opportunity = SimpleNamespace(
        opportunity_id=42,
        title="Books for All",
        funder="Community Foundation",
        deadline=date(2027, 1, 31),
        award_amount=Decimal("12500.00"),
        status="needs_review",
        created_at=now,
        requirements=[
            SimpleNamespace(
                id=7,
                description="Submit a project budget",
                application_type="application",
                evidence_text="Budget required",
                ai_rating=8,
            )
        ],
        documents=[
            SimpleNamespace(
                id=9,
                filename="grant-alert.eml",
                created_at=now,
                s3_object_key="private/internal/key",
            )
        ],
    )
    monkeypatch.setattr(
        opportunities.repository,
        "get_opportunity",
        lambda db, opportunity_id: opportunity if opportunity_id == 42 else None,
    )

    response = client.get("/api/opportunities/42")

    assert response.status_code == 200
    body = response.json()
    assert body["opportunity_id"] == 42
    assert body["requirements"][0]["description"] == "Submit a project budget"
    assert body["documents"][0]["filename"] == "grant-alert.eml"
    assert "s3_object_key" not in body["documents"][0]


def test_get_missing_opportunity_returns_404(client, monkeypatch):
    monkeypatch.setattr(opportunities.repository, "get_opportunity", lambda db, id: None)

    response = client.get("/api/opportunities/404")

    assert response.status_code == 404


def test_opportunities_require_a_valid_bearer_token():
    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.get("/api/opportunities")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer invalid-token"},
        {"Authorization": "Basic test-api-access-token-with-at-least-32-characters"},
    ],
)
def test_opportunities_reject_invalid_credentials(headers):
    with TestClient(app, headers=headers) as unauthenticated_client:
        response = unauthenticated_client.get("/api/opportunities")

    assert response.status_code == 401


def test_opportunities_fail_closed_when_access_token_is_not_configured(monkeypatch):
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(api_access_token=None),
    )

    with TestClient(app, headers=TEST_AUTH_HEADERS) as test_client:
        response = test_client.get("/api/opportunities")

    assert response.status_code == 503


def test_opportunities_fail_closed_when_access_token_is_too_short(monkeypatch):
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(api_access_token="short"),
    )

    with TestClient(app, headers=TEST_AUTH_HEADERS) as test_client:
        response = test_client.get("/api/opportunities")

    assert response.status_code == 503


def test_health_remains_public(client):
    app.dependency_overrides[get_db] = lambda: SimpleNamespace(
        execute=lambda statement: None,
    )
    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.get("/api/health")

    assert response.status_code == 200


def test_dashboard_origin_is_allowed_by_cors(client):
    response = client.options(
        "/api/opportunities",
        headers={
            "Origin": "http://127.0.0.1:8001",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:8001"
    assert "authorization" in response.headers["access-control-allow-headers"]
