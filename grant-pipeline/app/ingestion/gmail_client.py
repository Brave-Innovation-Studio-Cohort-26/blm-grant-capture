"""Communicates with Gmail (read-only).

Credentials come from GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and
GMAIL_REFRESH_TOKEN, so the same code runs locally, in Docker and on Railway.

To create a refresh token, put credentials.json in grant-pipeline/ and run:
    python -m app.ingestion.gmail_client --auth
then sign in as the grant mailbox. The token is written to .env.
"""

from __future__ import annotations

import base64
import logging
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.core.config import get_settings, require

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_URI = "https://oauth2.googleapis.com/token"

log = logging.getLogger(__name__)


@dataclass
class GmailMessage:
    id: str
    thread_id: str
    raw: bytes      # full MIME message, stored unchanged in the bucket
    payload: dict   # parsed structure, used by email_parser


def get_service():
    creds = Credentials(
        token=None,
        refresh_token=require("gmail_refresh_token"),
        client_id=require("gmail_client_id"),
        client_secret=require("gmail_client_secret"),
        token_uri=TOKEN_URI,
        scopes=SCOPES,
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def list_message_ids(service, label: str, limit: int) -> list[str]:
    """IDs of messages carrying the label, newest first, following pagination."""

    ids: list[str] = []
    page_token = None
    while len(ids) < limit:
        resp = (
            service.users()
            .messages()
            .list(
                userId="me",
                q=f"label:{label}",
                maxResults=min(100, limit - len(ids)),
                pageToken=page_token,
            )
            .execute(num_retries=3)
        )
        ids += [m["id"] for m in resp.get("messages", [])]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return ids


def fetch_message(service, message_id: str) -> GmailMessage:
    messages = service.users().messages()
    raw = messages.get(userId="me", id=message_id, format="raw").execute(num_retries=3)
    full = messages.get(userId="me", id=message_id, format="full").execute(num_retries=3)
    return GmailMessage(
        id=message_id,
        thread_id=raw["threadId"],
        raw=base64.urlsafe_b64decode(raw["raw"]),
        payload=full["payload"],
    )


def iter_messages(service=None) -> Iterator[GmailMessage]:
    settings = get_settings()
    service = service or get_service()
    ids = list_message_ids(service, settings.gmail_label, settings.gmail_max_messages)
    log.info("found %d messages with label %r", len(ids), settings.gmail_label)
    for message_id in ids:
        yield fetch_message(service, message_id)


def _authorize() -> None:
    """One-off local consent flow that stores the refresh token in .env."""

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)
    env = Path(".env")
    lines = [
        line
        for line in (env.read_text().splitlines() if env.exists() else [])
        if not line.startswith(("GMAIL_CLIENT_ID=", "GMAIL_CLIENT_SECRET=", "GMAIL_REFRESH_TOKEN="))
    ]
    lines += [
        f"GMAIL_CLIENT_ID={creds.client_id}",
        f"GMAIL_CLIENT_SECRET={creds.client_secret}",
        f"GMAIL_REFRESH_TOKEN={creds.refresh_token}",
    ]
    env.write_text("\n".join(lines) + "\n")
    print("Gmail credentials written to .env")


if __name__ == "__main__" and "--auth" in sys.argv:
    _authorize()
