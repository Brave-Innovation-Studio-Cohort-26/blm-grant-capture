"""Shared conservative text normalization for identity comparisons."""

from __future__ import annotations


def normalize_identity(value: str | None) -> str:
    """Normalize case and whitespace without discarding meaningful punctuation."""
    if value is None:
        return ""
    return " ".join(value.split()).lower()
