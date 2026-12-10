#!/usr/bin/env python3
"""Validate Markdown links, document-control metadata, and documentation freshness."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
MAX_VERIFICATION_AGE_DAYS = 180
SKIP_METADATA = {"documentation-quality-audit.md"}
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"\x60{3}.*?\x60{3}|~~~.*?~~~", re.DOTALL)
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)
VERIFIED_RE = re.compile(r"Last verified:\s*(\d{4}-\d{2}-\d{2})")
REQUIRED_METADATA = {
    "Last verified": VERIFIED_RE,
    "Applicable revision": re.compile(r"Applicable revision:\s*[^|]+"),
    "Audience": re.compile(r"Audience:\s*[^|]+"),
    "Owner": re.compile(r"Owner:\s*[^|]+"),
}


def heading_slug(value: str) -> str:
    tick = chr(96)
    value = re.sub(tick + r"([^" + tick + r"]*)" + tick, r"\1", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"<[^>]+>", "", value)
    value = value.strip().lower()
    value = re.sub(r"[^\w\- ]", "", value)
    return re.sub(r"[\s]+", "-", value)


def anchors_for(path: Path) -> set[str]:
    content = path.read_text(encoding="utf-8")
    anchors = {heading_slug(h) for h in HEADING_RE.findall(content)}
    anchors.update(re.findall(r"""<a\s+(?:[^>]*?)id=["']([^"']+)["']""", content, re.I))
    anchors.update(re.findall(r"""<[^>]+\s+id=["']([^"']+)["']""", content, re.I))
    return anchors


def check_links(path: Path, errors: list[str]) -> None:
    raw = path.read_text(encoding="utf-8")
    content = FENCE_RE.sub("", raw)
    for target in LINK_RE.findall(content):
        target = target.strip().strip("<>")
        if not target:
            continue
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc:
            continue
        destination = unquote(parsed.path)
        resolved = (path.parent / destination).resolve() if destination else path.resolve()
        if not resolved.exists():
            errors.append(f"{path.relative_to(ROOT)}: broken relative link {target}")
            continue
        if parsed.fragment and resolved.is_file() and resolved.suffix.lower() in {".md", ".markdown"}:
            if unquote(parsed.fragment) not in anchors_for(resolved):
                errors.append(
                    f"{path.relative_to(ROOT)}: missing anchor {target} "
                    f"(target: {resolved.relative_to(ROOT)})"
                )


def check_metadata(path: Path, errors: list[str], today: date) -> None:
    if path.name in SKIP_METADATA:
        return
    content = path.read_text(encoding="utf-8")
    for label, pattern in REQUIRED_METADATA.items():
        if not pattern.search(content):
            errors.append(f"{path.relative_to(ROOT)}: missing or invalid '{label}' metadata")

    match = VERIFIED_RE.search(content)
    if match:
        try:
            verified = date.fromisoformat(match.group(1))
        except ValueError:
            errors.append(f"{path.relative_to(ROOT)}: 'Last verified' is not a valid calendar date")
            return
        age_days = (today - verified).days
        if age_days < 0:
            errors.append(f"{path.relative_to(ROOT)}: 'Last verified' date is in the future")
        elif age_days > MAX_VERIFICATION_AGE_DAYS:
            errors.append(
                f"{path.relative_to(ROOT)}: documentation is {age_days} days old "
                f"(maximum {MAX_VERIFICATION_AGE_DAYS}); re-verify and update metadata"
            )


def main() -> int:
    errors: list[str] = []
    today = date.today()
    markdown_files = sorted(
        path for path in [ROOT / "README.md", *DOCS.rglob("*.md")]
        if path.is_file()
    )
    for path in markdown_files:
        check_links(path, errors)
        if path.is_relative_to(DOCS):
            check_metadata(path, errors, today)

    if errors:
        print("Documentation checks failed:")
        for error in errors:
            print(f" - {error}")
        return 1

    print(
        f"Documentation checks passed ({len(markdown_files)} Markdown files scanned; "
        f"verification age <= {MAX_VERIFICATION_AGE_DAYS} days)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
