"""Sends the extracted text to an LLM and receives structured grant information.

LLM_PROVIDER picks the backend: Gemini (production) or Ollama (local models
such as Llama, for testing). Both are given the ExtractionResult JSON schema
and their answer is validated with the same Pydantic model.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from functools import lru_cache
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings, require
from app.extraction.prompts import SYSTEM_INSTRUCTION, build_prompt
from app.extraction.schemas import ExtractionResult

log = logging.getLogger(__name__)

ATTEMPTS = 3
RETRYABLE_CODES = {429, 500, 502, 503, 504}

T = TypeVar("T", bound=BaseModel)


class RetryableError(Exception):
    """A temporary failure worth trying again."""


@lru_cache
def _gemini_client() -> genai.Client:
    return genai.Client(api_key=require("gemini_api_key"))


def _call_gemini(system: str, prompt: str, schema: type[BaseModel]) -> str:
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0,
    )
    try:
        response = _gemini_client().models.generate_content(
            model=get_settings().gemini_model,
            contents=prompt,
            config=config,
        )
    except errors.APIError as e:
        if e.code in RETRYABLE_CODES:
            raise RetryableError(str(e)) from e
        raise
    return response.text or ""


def _call_ollama(system: str, prompt: str, schema: type[BaseModel]) -> str:
    settings = get_settings()
    body = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "format": schema.model_json_schema(),
        "stream": False,
        # Ollama's default context is small and silently cuts off long emails.
        "options": {"temperature": 0, "num_ctx": settings.ollama_context},
    }
    request = urllib.request.Request(
        f"{settings.ollama_url.rstrip('/')}/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.ollama_timeout) as response:
            return json.load(response)["message"]["content"]
    except urllib.error.HTTPError as e:
        if e.code in RETRYABLE_CODES:
            raise RetryableError(f"Ollama HTTP {e.code}") from e
        raise RuntimeError(f"Ollama HTTP {e.code}: {e.read().decode(errors='replace')}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"cannot reach Ollama at {settings.ollama_url} ({e.reason}); is `ollama serve` running?"
        ) from e


def generate_json(system: str, prompt: str, schema: type[T]) -> T:
    """Ask the configured LLM for JSON matching `schema`, retrying temporary failures."""

    provider = get_settings().llm_provider
    call = _call_ollama if provider == "ollama" else _call_gemini

    for attempt in range(1, ATTEMPTS + 1):
        try:
            return schema.model_validate_json(call(system, prompt, schema))
        except (RetryableError, ValidationError) as e:
            if attempt == ATTEMPTS:
                raise
            wait = 5 * 2**attempt
            log.warning("%s attempt %d failed (%s); retrying in %ds", provider, attempt, e, wait)
            time.sleep(wait)
    raise AssertionError("unreachable")


def extract_opportunities(source_text: str, parser_hints: list) -> ExtractionResult:
    return generate_json(SYSTEM_INSTRUCTION, build_prompt(source_text, parser_hints), ExtractionResult)
