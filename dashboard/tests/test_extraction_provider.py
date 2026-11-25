import unittest
from types import SimpleNamespace
from unittest import mock

from pydantic import BaseModel

from app.extraction import llm_extractor


class ExtractionResultForTest(BaseModel):
    title: str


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


def _fail(*_args):
    raise AssertionError("this provider must not be called")


class ProviderSelectionTest(unittest.TestCase):
    def test_uses_configured_ollama_provider(self) -> None:
        calls = []

        def fake_ollama(system, prompt, schema):
            calls.append((system, prompt, schema))
            return '{"title":"Local model result"}'

        with mock.patch.object(
            llm_extractor, "get_settings", lambda: SimpleNamespace(llm_provider="ollama")
        ), mock.patch.object(llm_extractor, "_call_ollama", fake_ollama), mock.patch.object(
            llm_extractor, "_call_gemini", _fail
        ), mock.patch.object(llm_extractor, "_call_claude", _fail):
            result = llm_extractor.generate_json(
                "system instructions", "extract this", ExtractionResultForTest
            )

        self.assertEqual(result.title, "Local model result")
        self.assertEqual(calls, [("system instructions", "extract this", ExtractionResultForTest)])


class ClaudeProviderTest(unittest.TestCase):
    def _run(self, response):
        captured = {}

        def parse(**kwargs):
            captured.update(kwargs)
            return response

        fake = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
        with mock.patch.object(llm_extractor, "get_settings", _claude_settings), mock.patch.object(
            llm_extractor, "_claude_client", lambda: fake
        ), mock.patch.object(llm_extractor, "_call_gemini", _fail), mock.patch.object(
            llm_extractor, "_call_ollama", _fail
        ):
            result = llm_extractor.generate_json("sys", "extract this", ExtractionResultForTest)
        return result, captured

    def test_uses_claude_structured_outputs(self) -> None:
        result, captured = self._run(
            _FakeParsedResponse(ExtractionResultForTest(title="Claude result"))
        )

        self.assertEqual(result.title, "Claude result")
        self.assertEqual(captured["model"], "claude-opus-5-5")
        self.assertEqual(captured["system"], "sys")
        self.assertEqual(captured["messages"], [{"role": "user", "content": "extract this"}])
        self.assertIs(captured["output_format"], ExtractionResultForTest)
        self.assertEqual(captured["output_config"], {"effort": "high"})
        self.assertEqual(captured["fallbacks"], "default")

    def test_refusal_is_reported_not_parsed(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "refusal"):
            self._run(_FakeParsedResponse(None, stop_reason="refusal"))

    def test_truncated_output_is_reported(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "max_tokens"):
            self._run(_FakeParsedResponse(None, stop_reason="max_tokens"))

    def test_real_extraction_schema_converts_to_claude_output_format(self) -> None:
        from anthropic.lib._parse._transform import to_json_output_format

        from app.extraction.schemas import ExtractionResult

        fmt = to_json_output_format(ExtractionResult)
        self.assertEqual(fmt["type"], "json_schema")
        self.assertIn("opportunities", fmt["schema"]["properties"])


class RetryBehaviorTest(unittest.TestCase):
    def test_ollama_connection_failure_is_retryable(self) -> None:
        settings = SimpleNamespace(
            ollama_model="test-model",
            ollama_url="http://localhost:11434",
            ollama_context=4096,
            ollama_timeout=5,
        )
        with mock.patch.object(llm_extractor, "get_settings", lambda: settings), mock.patch.object(
            llm_extractor.urllib.request, "urlopen", side_effect=llm_extractor.urllib.error.URLError("offline")
        ):
            with self.assertRaises(llm_extractor.RetryableError):
                llm_extractor._call_ollama("system", "prompt", ExtractionResultForTest)

    def test_retryable_provider_errors_use_bounded_outer_retries(self) -> None:
        calls = []

        def temporary_failure(*_args):
            calls.append(True)
            raise llm_extractor.RetryableError("temporary outage")

        settings = SimpleNamespace(llm_provider="ollama")
        with mock.patch.object(llm_extractor, "get_settings", lambda: settings), mock.patch.object(
            llm_extractor, "_call_ollama", temporary_failure
        ), mock.patch.object(llm_extractor.time, "sleep") as sleep:
            with self.assertRaises(llm_extractor.RetryableError):
                llm_extractor.generate_json("system", "prompt", ExtractionResultForTest)

        self.assertEqual(len(calls), llm_extractor.ATTEMPTS)
        self.assertEqual(sleep.call_count, llm_extractor.ATTEMPTS - 1)


if __name__ == "__main__":
    unittest.main()
