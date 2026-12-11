import hashlib
import json

from app.extraction.run_audit import PROMPT_VERSION, build_extraction_snapshot


def test_snapshot_is_deterministic_and_contains_exact_model_messages():
    source = "Subject: Funding\nA grant is open."
    hints = [{"title": "Example", "confidence": 0.8}]

    first = build_extraction_snapshot(source, hints)
    second = build_extraction_snapshot(source, hints)
    decoded = json.loads(first.payload)

    assert first.payload == second.payload
    assert first.input_sha256 == hashlib.sha256(first.payload).hexdigest()
    assert first.system_prompt_sha256 == hashlib.sha256(
        decoded["system_instruction"].encode("utf-8")
    ).hexdigest()
    assert decoded["prompt_version"] == PROMPT_VERSION
    assert decoded["user_prompt"].endswith("<<<SOURCE\n" + source + "\nSOURCE>>>")
    assert '"title": "Example"' in decoded["user_prompt"]


def test_snapshot_hash_changes_when_source_or_parser_hints_change():
    baseline = build_extraction_snapshot("Source A", [{"type": "grant"}])
    changed_source = build_extraction_snapshot("Source B", [{"type": "grant"}])
    changed_hints = build_extraction_snapshot("Source A", [{"type": "other"}])

    assert baseline.input_sha256 != changed_source.input_sha256
    assert baseline.input_sha256 != changed_hints.input_sha256
    assert baseline.parser_hints_sha256 != changed_hints.parser_hints_sha256


def test_snapshot_is_not_a_database_or_log_payload():
    snapshot = build_extraction_snapshot("Sensitive source body", [])
    assert b"Sensitive source body" in snapshot.payload
    assert snapshot.input_sha256 not in snapshot.payload.decode("utf-8")
