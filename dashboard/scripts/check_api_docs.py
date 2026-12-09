#!/usr/bin/env python3
"""Check that documented API method/path references still exist in FastAPI OpenAPI."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_DOC = ROOT / "docs" / "api.md"
METHOD_PATH_RE = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\s+[\x60'\"]?(/api/[^\s\x60'\"<>]+)",
    re.IGNORECASE,
)


def same_route_shape(documented: str, actual: str) -> bool:
    left = documented.split("/")
    right = actual.split("/")
    if len(left) != len(right):
        return False
    return all(
        (
            (a.startswith("{") and a.endswith("}") and b.startswith("{") and b.endswith("}"))
            or a == b
            or (a.isdigit() and b.startswith("{") and b.endswith("}"))
        )
        for a, b in zip(left, right)
    )


def main() -> int:
    sys.path.insert(0, str(ROOT / "dashboard"))
    try:
        from app.main import create_app
    except Exception as error:  # pragma: no cover - surfaced in CI diagnostics
        print(f"Could not import FastAPI application for OpenAPI validation: {error}")
        return 1

    schema = create_app().openapi()
    available = {
        (method.upper(), path)
        for path, operations in schema.get("paths", {}).items()
        for method in operations
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    }
    documented = {
        (method.upper(), path.split("?", 1)[0].rstrip(".,);"))
        for method, path in METHOD_PATH_RE.findall(API_DOC.read_text(encoding="utf-8"))
    }

    errors = []
    for method, path in sorted(documented):
        if not any(
            method == actual_method and same_route_shape(path, actual_path)
            for actual_method, actual_path in available
        ):
            errors.append(f"{method} {path} is not present in the FastAPI OpenAPI schema")

    if errors:
        print("API documentation drift detected:")
        for error in errors:
            print(f" - {error}")
        return 1

    print(
        "API documentation references are valid "
        f"({len(documented)} method/path references checked against {len(available)} OpenAPI operations)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
