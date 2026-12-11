"""Build privacy-conscious, reproducible extraction request snapshots."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from app.extraction.prompts import SYSTEM_INSTRUCTION, build_prompt

PROMPT_VERSION = "extract_v1"


@dataclass(frozen=True)
class ExtractionSnapshot:
    payload: bytes
    input_sha256: str
    system_prompt_sha256: str
    parser_hints_sha256: str


def build_extraction_snapshot(source_text: str, parser_hints: list) -> ExtractionSnapshot:
    """Serialize the exact system/user messages sent to the model, deterministically."""
    user_prompt = build_prompt(source_text, parser_hints)
    hints_json = json.dumps(parser_hints, default=str, sort_keys=True, separators=(",", ":"))
    payload = json.dumps(
        {
            "format_version": 1,
            "prompt_version": PROMPT_VERSION,
            "system_instruction": SYSTEM_INSTRUCTION,
            "user_prompt": user_prompt,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return ExtractionSnapshot(
        payload=payload,
        input_sha256=hashlib.sha256(payload).hexdigest(),
        system_prompt_sha256=hashlib.sha256(SYSTEM_INSTRUCTION.encode("utf-8")).hexdigest(),
        parser_hints_sha256=hashlib.sha256(hints_json.encode("utf-8")).hexdigest(),
    )
