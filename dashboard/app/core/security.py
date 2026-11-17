"""Baseline browser security headers for the dashboard.

This middleware does not set a Content-Security-Policy. Vercel also declares a
separate CSP in dashboard/vercel.json; verify the effective headers when deployed.
"""
from __future__ import annotations

from collections.abc import Iterable


class SecurityHeadersMiddleware:
    """ASGI middleware adding defensive headers without changing response bodies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {key.lower() for key, _ in headers}
                additions = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"cross-origin-opener-policy", b"same-origin"),
                ]
                if path == "/api" or path.startswith("/api/"):
                    additions.extend([
                        (b"cache-control", b"no-store"),
                        (b"pragma", b"no-cache"),
                    ])
                headers.extend((key, value) for key, value in additions if key not in existing)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
