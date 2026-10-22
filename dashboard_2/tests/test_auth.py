from fastapi.testclient import TestClient

from app.api import cron, opportunities
from app.db.database import get_db
from app.main import app

client = TestClient(app)
CRON_SECRET = "test-cron-secret-that-is-long-enough-123456"
API_TOKEN = "test-api-token-that-is-long-enough-123456"


def test_opportunities_require_bearer_token() -> None:
    response = client.get("/api/opportunities")
    assert response.status_code == 401


def test_opportunity_list_returns_live_api_shape(monkeypatch) -> None:
    class FakeDatabase:
        pass

    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: FakeDatabase())
    monkeypatch.setattr(
        opportunities.repository,
        "list_opportunities",
        lambda *_args, **_kwargs: ([], 0),
    )
    response = client.get(
        "/api/opportunities",
        headers={"Authorization": f"Bearer {API_TOKEN}"},
    )
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 25, "offset": 0}


def test_cron_route_requires_its_own_secret() -> None:
    response = client.get("/api/cron/ingest")
    assert response.status_code == 401


def test_api_health_is_public(monkeypatch) -> None:
    class FakeDatabase:
        def execute(self, _statement):
            return 1

    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: FakeDatabase())
    response = client.get("/api/health")
    assert response.status_code == 200


def test_cron_secret_authorizes_a_run(monkeypatch) -> None:
    monkeypatch.setattr(
        cron,
        "run_one_message",
        lambda: {"status": "idle", "message": "No pending message."},
    )
    response = client.get(
        "/api/cron/ingest",
        headers={"Authorization": f"Bearer {CRON_SECRET}"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "idle"
