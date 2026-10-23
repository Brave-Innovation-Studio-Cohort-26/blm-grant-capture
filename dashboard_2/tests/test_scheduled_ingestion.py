import pytest
from sqlalchemy.dialects import postgresql

from app.orchestration import process_scheduled_message as scheduled


class FakeMessagesApi:
    def list(self, **_kwargs):
        return self

    def execute(self, **_kwargs):
        return {
            "messages": [
                {"id": "already-processed"},
                {"id": "first-pending"},
                {"id": "second-pending"},
            ],
            "nextPageToken": "next-page",
        }


def test_claim_query_allows_retries_and_stale_run_recovery() -> None:
    statements = []

    class FakeDatabase:
        def execute(self, statement):
            statements.append(statement)

        def scalar(self, statement):
            statements.append(statement)
            return "message-1"

    class Transaction:
        def __enter__(self):
            return FakeDatabase()

        def __exit__(self, *_args):
            return False

    class FakeSessionFactory:
        def begin(self):
            return Transaction()

    assert scheduled._claim(FakeSessionFactory(), "message-1")
    insert_sql = str(
        statements[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    claim_sql = str(
        statements[-1].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ON CONFLICT (gmail_message_id) DO NOTHING" in insert_sql
    assert "'pending'" in claim_sql
    assert "'failed'" in claim_sql
    assert "'processing'" in claim_sql
    assert "interval '15 minutes'" in claim_sql


def test_page_claims_at_most_one_unprocessed_message(monkeypatch) -> None:
    claimed = []
    monkeypatch.setattr(
        scheduled,
        "_completed_ids",
        lambda _sessions, _ids: {"already-processed"},
    )
    monkeypatch.setattr(
        scheduled,
        "_claim",
        lambda _sessions, message_id: claimed.append(message_id) or True,
    )
    monkeypatch.setattr(
        scheduled,
        "_process_claimed_message",
        lambda _service, _sessions, message_id: {
            "status": "processed",
            "message_id": message_id,
            "opportunities": 1,
        },
    )

    result, next_page = scheduled._process_page(
        object(),
        FakeMessagesApi(),
        object(),
        None,
        "opportunities",
    )

    assert result == {
        "status": "processed",
        "message_id": "first-pending",
        "opportunities": 1,
    }
    assert claimed == ["first-pending"]
    assert next_page == "next-page"


def test_failed_message_is_marked_failed_and_propagates_error(monkeypatch) -> None:
    finished = []

    def fail_fetch(_service, _message_id):
        raise ValueError("message could not be parsed")

    monkeypatch.setattr(scheduled.gmail_client, "fetch_message", fail_fetch)
    monkeypatch.setattr(
        scheduled,
        "_finish",
        lambda _sessions, message_id, status, **kwargs: finished.append(
            (message_id, status, kwargs.get("error"))
        ),
    )

    with pytest.raises(ValueError, match="could not be parsed"):
        scheduled._process_claimed_message(object(), object(), "message-1")

    assert finished == [("message-1", "failed", "ValueError")]


def test_successful_message_records_processed_result(monkeypatch) -> None:
    finished = []
    monkeypatch.setattr(
        scheduled.gmail_client,
        "fetch_message",
        lambda _service, _message_id: {"id": "message-1"},
    )
    monkeypatch.setattr(scheduled, "get_storage", lambda: object())
    monkeypatch.setattr(
        scheduled,
        "ingest_message",
        lambda _message, _storage: object(),
    )
    monkeypatch.setattr(
        scheduled,
        "process_message",
        lambda _ingested, _sessions: 3,
    )
    monkeypatch.setattr(
        scheduled,
        "_finish",
        lambda _sessions, message_id, status, **kwargs: finished.append(
            (message_id, status, kwargs.get("count"))
        ),
    )

    result = scheduled._process_claimed_message(object(), object(), "message-1")

    assert result == {
        "status": "processed",
        "message_id": "message-1",
        "opportunities": 3,
    }
    assert finished == [("message-1", "processed", 3)]
