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
