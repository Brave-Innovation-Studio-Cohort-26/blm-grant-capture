from pydantic import BaseModel
from types import SimpleNamespace

from app.extraction import llm_extractor


class ExtractionResultForTest(BaseModel):
    title: str


def test_generate_json_uses_configured_ollama_provider(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        llm_extractor,
        "get_settings",
        lambda: SimpleNamespace(llm_provider="ollama"),
    )
    monkeypatch.setattr(
        llm_extractor,
        "_call_ollama",
        lambda system, prompt, schema: (
            calls.append((system, prompt, schema)) or '{"title":"Local model result"}'
        ),
    )
    def fail_gemini(*_args):
        raise AssertionError("Gemini must not be called")

    monkeypatch.setattr(llm_extractor, "_call_gemini", fail_gemini)

    result = llm_extractor.generate_json(
        "system instructions",
        "extract this",
        ExtractionResultForTest,
    )

    assert result.title == "Local model result"
    assert calls == [
        ("system instructions", "extract this", ExtractionResultForTest)
    ]


class _FakeParsedResponse:
    def __init__(self, parsed_output, stop_reason="end_turn"):
        self.parsed_output = parsed_output
        self.stop_reason = stop_reason
        self.model = "claude-opus-5-5"
        self.usage = SimpleNamespace(input_tokens=10, output_tokens=5)
        self._request_id = "req_test"


def _claude_settings():
    return SimpleNamespace(
        llm_provider="claude",
        anthropic_model="claude-opus-5-5",
        anthropic_effort="high",
    )


def _install_fake_claude(monkeypatch, response):
    captured = {}

    def parse(**kwargs):
        captured.update(kwargs)
        return response

    fake = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(llm_extractor, "get_settings", _claude_settings)
    monkeypatch.setattr(llm_extractor, "_claude_client", lambda: fake)
    return captured


def test_generate_json_uses_claude_structured_outputs(monkeypatch) -> None:
    captured = _install_fake_claude(
        monkeypatch, _FakeParsedResponse(ExtractionResultForTest(title="Claude result"))
    )

    def fail(*_args):
        raise AssertionError("other providers must not be called")

    monkeypatch.setattr(llm_extractor, "_call_gemini", fail)
    monkeypatch.setattr(llm_extractor, "_call_ollama", fail)

    result = llm_extractor.generate_json("sys", "extract this", ExtractionResultForTest)

    assert result.title == "Claude result"
    assert captured["model"] == "claude-opus-5-5"
    assert captured["system"] == "sys"
    assert captured["messages"] == [{"role": "user", "content": "extract this"}]
    assert captured["output_format"] is ExtractionResultForTest
    assert captured["output_config"] == {"effort": "high"}
    assert captured["fallbacks"] == "default"


def test_claude_refusal_is_reported_not_parsed(monkeypatch) -> None:
    import pytest

    _install_fake_claude(monkeypatch, _FakeParsedResponse(None, stop_reason="refusal"))
    with pytest.raises(RuntimeError, match="refusal"):
        llm_extractor.generate_json("sys", "extract this", ExtractionResultForTest)


def test_real_extraction_schema_converts_to_claude_output_format() -> None:
    from anthropic.lib._parse._transform import to_json_output_format

    from app.extraction.schemas import ExtractionResult

    fmt = to_json_output_format(ExtractionResult)
    assert fmt["type"] == "json_schema"
    assert "opportunities" in fmt["schema"]["properties"]
