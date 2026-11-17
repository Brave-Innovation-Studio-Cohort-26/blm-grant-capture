"""Regression tests for application-level security response headers."""
import unittest

from app.core.security import SecurityHeadersMiddleware


class SecurityHeadersTests(unittest.IsolatedAsyncioTestCase):
    async def _response_headers(self, path):
        captured = []

        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            captured.append(message)

        middleware = SecurityHeadersMiddleware(app)
        await middleware({"type": "http", "path": path, "headers": []}, receive, send)
        return dict(captured[0]["headers"])

    async def test_baseline_headers_are_present(self):
        headers = await self._response_headers("/")
        self.assertEqual(headers[b"x-content-type-options"], b"nosniff")
        self.assertEqual(headers[b"x-frame-options"], b"DENY")
        self.assertEqual(headers[b"referrer-policy"], b"strict-origin-when-cross-origin")
        self.assertEqual(headers[b"cross-origin-opener-policy"], b"same-origin")
        self.assertNotIn(b"cache-control", headers)

    async def test_api_responses_are_not_cached(self):
        headers = await self._response_headers("/api/reports/portfolio")
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertEqual(headers[b"pragma"], b"no-cache")

    async def test_existing_security_header_is_not_duplicated(self):
        sent = []

        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"x-frame-options", b"SAMEORIGIN")]})

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            sent.append(message)

        await SecurityHeadersMiddleware(app)(
            {"type": "http", "path": "/", "headers": []}, receive, send
        )
        values = [v for k, v in sent[0]["headers"] if k == b"x-frame-options"]
        self.assertEqual(values, [b"SAMEORIGIN"])
