"""Sends extracted source text to Gemini for structured grant information."""

from __future__ import annotations

import logging
import time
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


def generate_json(system: str, prompt: str, schema: type[T]) -> T:
    """Ask Gemini for JSON matching `schema`, retrying temporary failures."""

    for attempt in range(1, ATTEMPTS + 1):
        try:
            return schema.model_validate_json(_call_gemini(system, prompt, schema))
        except (RetryableError, ValidationError) as e:
            if attempt == ATTEMPTS:
                raise
            wait = 5 * 2**attempt
            log.warning("Gemini attempt %d failed (%s); retrying in %ds", attempt, e, wait)
            time.sleep(wait)
    raise AssertionError("unreachable")


def extract_opportunities(source_text: str, parser_hints: list) -> ExtractionResult:
    return generate_json(SYSTEM_INSTRUCTION, build_prompt(source_text, parser_hints), ExtractionResult)
