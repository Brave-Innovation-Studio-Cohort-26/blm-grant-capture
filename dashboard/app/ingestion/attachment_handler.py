"""Pulls attachments out of a raw email so they can be stored and read."""

from __future__ import annotations

import email
import re
from dataclasses import dataclass
from email import policy


@dataclass
class Attachment:
    filename: str
    content_type: str
    data: bytes
    storage_key: str = ""


def safe_filename(name: str) -> str:
    """Strip any path and unusual characters so the name is safe as a storage key."""

    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^\w.\- ]", "_", name).strip(" .")
    return name[:150] or "attachment"


def is_pdf(attachment: Attachment) -> bool:
    return attachment.content_type == "application/pdf" or attachment.filename.lower().endswith(".pdf")


def extract_attachments(raw: bytes) -> list[Attachment]:
    """Real attachments plus inline PDFs; inline images such as logos are skipped."""

    message = email.message_from_bytes(raw, policy=policy.default)
    attachments: list[Attachment] = []
    used: set[str] = set()
    for part in message.walk():
        if part.is_multipart() or not part.get_filename():
            continue
        content_type = part.get_content_type()
        if part.get_content_disposition() != "attachment" and content_type != "application/pdf":
            continue
        data = part.get_payload(decode=True)
        if not data:
            continue

        name = base = safe_filename(part.get_filename())
        n = 1
        while name in used:
            n += 1
            name = f"{n}_{base}"
        used.add(name)
        attachments.append(Attachment(name, content_type, data))
    return attachments
