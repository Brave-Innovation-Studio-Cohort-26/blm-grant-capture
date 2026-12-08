"""Loads the versioned system prompt and builds an extraction request."""

import json
from pathlib import Path

_PROMPT_V1 = Path(__file__).with_name("prompts") / "extract_v1.md"


def load_system_instruction() -> str:
    """Load the versioned extraction prompt from the package."""
    return _PROMPT_V1.read_text(encoding="utf-8").strip()


SYSTEM_INSTRUCTION = load_system_instruction()


def build_prompt(source_text: str, parser_hints: list) -> str:
    hints = json.dumps(parser_hints, default=str, indent=1) if parser_hints else "none"
    return (
        "Hints from a rule-based parser (may be incomplete or wrong; the source wins):\n"
        f"{hints}\n\n"
        "Source:\n<<<SOURCE\n"
        f"{source_text}\n"
        "SOURCE>>>"
    )
