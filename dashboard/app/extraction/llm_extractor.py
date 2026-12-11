"""Sends extracted text to Claude, Gemini, or a local Ollama model for structured data."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from functools import lru_cache
from typing import TypeVar

import anthropic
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
def _claude_client() -> anthropic.Anthropic:
    # The outer provider loop owns retries so attempts and delays stay bounded.
    return anthropic.Anthropic(api_key=require("anthropic_api_key"), max_retries=0)


def _call_claude(system: str, prompt: str, schema: type[BaseModel]) -> str:
    """Ask Claude for output constrained to `schema` via structured outputs."""

    settings = get_settings()
    try:
        response = _claude_client().beta.messages.parse(
            model=settings.anthropic_model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            output_config={"effort": settings.anthropic_effort},
            # If a safety classifier declines, the API re-runs the request on a
            # fallback model chosen by refusal category instead of failing.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.APIConnectionError as error:
        raise RetryableError(str(error)) from error
    except anthropic.APIStatusError as error:
        if error.status_code in RETRYABLE_CODES:
            raise RetryableError(str(error)) from error
        raise

    log.info(
        "claude extraction model=%s stop_reason=%s input_tokens=%s output_tokens=%s request_id=%s",
        response.model,
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
        response._request_id,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to extract this source (refusal)")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude output hit max_tokens before the extraction was complete")
    if response.parsed_output is None:
        raise RuntimeError(f"Claude returned no structured output (stop_reason={response.stop_reason})")
    return response.parsed_output.model_dump_json()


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
    except errors.APIError as error:
        if error.code in RETRYABLE_CODES:
            raise RetryableError(str(error)) from error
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
    except urllib.error.HTTPError as error:
        if error.code in RETRYABLE_CODES:
            raise RetryableError(f"Ollama HTTP {error.code}") from error
        raise RuntimeError(
            f"Ollama HTTP {error.code}: {error.read().decode(errors='replace')}"
        ) from error
    except urllib.error.URLError as error:
        raise RetryableError(
            f"cannot reach Ollama at {settings.ollama_url} ({error.reason}); "
            "is ollama serve running?"
        ) from error


def generate_json(system: str, prompt: str, schema: type[T]) -> T:
    """Ask the configured LLM for JSON matching `schema`, retrying temporary failures."""

    provider = get_settings().llm_provider
    call = {
        "claude": _call_claude,
        "gemini": _call_gemini,
        "ollama": _call_ollama,
    }[provider]

    for attempt in range(1, ATTEMPTS + 1):
        try:
            return schema.model_validate_json(call(system, prompt, schema))
        except (RetryableError, ValidationError) as error:
            if attempt == ATTEMPTS:
                raise
            wait = 2**attempt
            log.warning(
                "%s attempt %d failed (%s); retrying in %ds",
                provider,
                attempt,
                type(error).__name__,
                wait,
            )
            time.sleep(wait)
    raise AssertionError("unreachable")


def extract_opportunities(source_text: str, parser_hints: list) -> ExtractionResult:
    return generate_json(
        SYSTEM_INSTRUCTION,
        build_prompt(source_text, parser_hints),
        ExtractionResult,
    )
