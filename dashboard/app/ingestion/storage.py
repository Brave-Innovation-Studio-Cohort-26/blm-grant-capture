"""Private Supabase Storage adapter using its S3-compatible endpoint."""

from __future__ import annotations

from typing import Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings, require


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def get(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...
    def delete(self, key: str) -> None: ...


class SupabaseStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.bucket = require("supabase_storage_bucket")
        self.client = boto3.client(
            "s3",
            endpoint_url=require("supabase_s3_endpoint"),
            aws_access_key_id=require("supabase_s3_access_key"),
            aws_secret_access_key=require("supabase_s3_secret_key"),
            region_name=settings.supabase_s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        size = self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        if size != len(data):
            raise RuntimeError(f"upload of {key} stored {size} bytes, expected {len(data)}")

    def get(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as error:
            if error.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise


def get_storage() -> Storage:
    return SupabaseStorage()


def eml_key(message_id: str) -> str:
    return f"emails/{message_id}/message.eml"


def attachment_key(message_id: str, filename: str) -> str:
    return f"emails/{message_id}/attachments/{filename}"
