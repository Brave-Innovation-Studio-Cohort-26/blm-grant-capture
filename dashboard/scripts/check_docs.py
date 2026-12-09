#!/usr/bin/env python3
"""Validate repository Markdown links and document-control metadata."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
SKIP_METADATA = {"documentation-quality-audit.md"}
LINK_RE = re.compile(r"(?<!!)\\[[^\\]]*\\]\\(([^)]+)\\)")
FENCE_RE = re.compile(r"\\x60\\x60\\x60.*?\\x60\\x60\\x60|~~~.*?~~~", re.DOTALL)
HEADING_RE = re.compile(r"^\\s{0,3}#{1,6}\\s+(.+?)\\s*#*\\s*$", re.MULTILINE)
REQUIRED_METADATA = {
    "Last verified": re.compile(r"Last verified:\\s*\\d{4}-\\d{2}-\\d{2}"),
    "Applicable revision": re.compile(r"Applicable revision:\\s*[^|]+"),
    "Audience": re.compile(r"Audience:\\s*[^|]+"),
    "Owner": re.compile(r"Owner:\\s*[^|]+"),
}


def heading_slug(value: str) -> str:
    tick = chr(96)
    value = re.sub(tick + r"([^" + tick + r"]*)" + tick, r"\\1", value)
    value = re.sub(r"\\[([^\\]]+)\\]\\([^)]+\\)", r"\\1", value)
    value = re.sub(r"<[^>]+>", "", value)
    value = value.strip().lower()
    value = re.sub(r"[^\\w\\- ]", "", value)
    return re.sub(r"[\\s]+", "-", value)


def anchors_for(path: Path) -> set[str]:
    content = path.read_text(encoding="utf-8")
    anchors = {heading_slug(h) for h in HEADING_RE.findall(content)}
    anchors.update(re.findall(r"""<a\\s+(?:[^>]*?)id=["']([^"']+)["']""", content, re.I))
    anchors.update(re.findall(r"""<[^>]+\\s+id=["']([^"']+)["']""", content, re.I))
    return anchors


def check_links(path: Path, errors: list[str]) -> None:
    raw = path.read_text(encoding="utf-8")
    content = FENCE_RE.sub("", raw)
    for target in LINK_RE.findall(content):
        target = target.strip().strip("<>")
        if not target or target.startswith("#"):
            if target.startswith("#"):
                fragment = unquote(target[1:])
                if fragment and fragment not in anchors_for(path):
                    errors.append(f"{path.relative_to(ROOT)}: missing anchor #{fragment}")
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


def check_metadata(path: Path, errors: list[str]) -> None:
    if path.name in SKIP_METADATA:
        return
    content = path.read_text(encoding="utf-8")
    for label, pattern in REQUIRED_METADATA.items():
        if not pattern.search(content):
            errors.append(f"{path.relative_to(ROOT)}: missing or invalid '{label}' metadata")


def main() -> int:
    errors: list[str] = []
    markdown_files = sorted(
        path for path in [ROOT / "README.md", *DOCS.rglob("*.md")]
        if path.is_file()
    )
    for path in markdown_files:
        check_links(path, errors)
        if path.is_relative_to(DOCS):
            check_metadata(path, errors)

    if errors:
        print("Documentation checks failed:")
        for error in errors:
            print(f" - {error}")
        return 1

    print(f"Documentation checks passed ({len(markdown_files)} Markdown files scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
