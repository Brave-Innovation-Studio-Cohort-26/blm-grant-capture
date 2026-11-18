"""Spreadsheet-safe CSV export of the pipeline (pure)."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping
from typing import Any

from app.pipeline import rules

HEADER = ("name", "funder", "program", "amount", "stage", "outcome", "deadline", "cycle",
          "timeline", "decision_process", "notes")
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value: Any) -> str:
    """Stop spreadsheets from running a cell as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_STARTS) else text


def build_csv(grants: Iterable[Mapping[str, Any]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(HEADER)
    for g in grants:
        writer.writerow([csv_cell(v) for v in (
            g["title"], g["funder"], g["program"], g["award_amount"], rules.STAGES[g["stage"]],
            g["outcome"], g["deadline"], g["cycle"], g["timeline"], g["decision_process"], g["notes"])])
    return out.getvalue()
