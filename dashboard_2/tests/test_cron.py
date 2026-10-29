from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api import cron
from app.main import app

client = TestClient(app)


def test_cron_route_requires_configuration(monkeypatch) -> None:
    monkeypatch.setattr(
        cron,
        "get_settings",
        lambda: SimpleNamespace(cron_secret=None),
    )

    assert client.get("/api/cron/ingest").status_code == 503


def test_cron_route_rejects_missing_or_invalid_bearer(monkeypatch) -> None:
    monkeypatch.setattr(
        cron,
        "get_settings",
        lambda: SimpleNamespace(cron_secret="s" * 32),
    )

    assert client.get("/api/cron/ingest").status_code == 401
    assert client.get(
        "/api/cron/ingest",
        headers={"Authorization": "Bearer incorrect"},
    ).status_code == 401


def test_cron_route_runs_one_bounded_ingestion(monkeypatch) -> None:
    monkeypatch.setattr(
        cron,
        "get_settings",
        lambda: SimpleNamespace(cron_secret="s" * 32),
    )
    monkeypatch.setattr(
        cron,
        "run_one_message",
        lambda: {"status": "processed", "opportunities": 2},
    )

    response = client.get(
        "/api/cron/ingest",
        headers={"Authorization": f"Bearer {'s' * 32}"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "processed", "opportunities": 2}
