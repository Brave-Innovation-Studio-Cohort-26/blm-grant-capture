"""Object storage for raw emails and attachments.

Uses the Railway bucket (S3-compatible) when BUCKET is set. Otherwise files go
to a local ./data folder, so Docker runs never touch the production bucket.

Keys:
    emails/{message_id}/message.eml
    emails/{message_id}/attachments/{filename}
    processed/{message_id}        written only after the email is saved to the DB
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings, require

log = logging.getLogger(__name__)


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def get(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...


class BucketStorage:
    def __init__(self) -> None:
        import boto3

        self.bucket = require("bucket")
        self.client = boto3.client(
            "s3",
            endpoint_url=require("endpoint"),
            aws_access_key_id=require("access_key_id"),
            aws_secret_access_key=require("secret_access_key"),
            region_name=get_settings().region,
        )

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        # Read the size back so a truncated upload fails loudly.
        size = self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        if size != len(data):
            raise RuntimeError(f"upload of {key} stored {size} bytes, expected {len(data)}")

    def get(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise


class LocalStorage:
    def __init__(self, root: str = "data") -> None:
        self.root = Path(root)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()


def get_storage() -> Storage:
    if get_settings().bucket:
        return BucketStorage()
    log.warning("BUCKET not set; storing files under ./data instead of the Railway bucket")
    return LocalStorage()


def eml_key(message_id: str) -> str:
    return f"emails/{message_id}/message.eml"


def attachment_key(message_id: str, filename: str) -> str:
    return f"emails/{message_id}/attachments/{filename}"


def processed_key(message_id: str) -> str:
    return f"processed/{message_id}"
