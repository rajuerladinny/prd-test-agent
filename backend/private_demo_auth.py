"""HTTP Basic gate for a single-owner private demonstration.

Authentication runs at the ASGI boundary, before static files or API routes.
Use only behind a trusted HTTPS-terminating reverse proxy.
"""
import base64
import binascii
import hmac
import os
import re

from starlette.responses import PlainTextResponse


class PrivateDemoAuth:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        username = os.getenv("DEMO_USERNAME", "")
        password = os.getenv("DEMO_PASSWORD", "")
        if not username or not password:
            await PlainTextResponse("Private demo credentials are not configured.", 503)(
                scope, receive, send
            )
            return
        # Permit only the minimal health probe needed by the container platform.
        if scope["path"] == "/health":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        # Runner exports use their own read-only credential and dependency.
        runner_path = re.fullmatch(
            r"/api/orchestration/runs/[0-9a-f-]{36}/(?:(?:playwright|cypress|selenium)/approved-batch/[0-9a-f]{40}|playwright/REQ-[0-9]{3,}-(?:POSITIVE|NEGATIVE|EDGE_CASE)/approved/[0-9a-f]{40})",
            scope["path"])
        if (runner_path and headers.get(b"authorization", b"").startswith(b"Bearer ")
                and scope["method"] in ("GET", "POST")):
            await self.app(scope, receive, send)
            return

        authorization = headers.get(b"authorization", b"")
        valid = False
        if authorization.startswith(b"Basic ") and len(authorization) < 8192:
            try:
                decoded = base64.b64decode(authorization[6:], validate=True).decode("utf-8")
                supplied_user, supplied_password = decoded.split(":", 1)
                valid = (hmac.compare_digest(supplied_user.encode("utf-8"), username.encode("utf-8"))
                         & hmac.compare_digest(supplied_password.encode("utf-8"), password.encode("utf-8")))
            except (ValueError, UnicodeError, binascii.Error):
                pass
        if not valid:
            await PlainTextResponse(
                "Sign in to the private PRD Test Agent demo.", 401,
                headers={"WWW-Authenticate": 'Basic realm="PRD Test Agent Private Demo"',
                         "Cache-Control": "no-store"},
            )(scope, receive, send)
            return
        if scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            origin = os.getenv("REVIEW_ORIGIN", "http://127.0.0.1:4173").encode()
            if headers.get(b"origin") != origin:
                await PlainTextResponse("Open the configured review page.", 403)(scope, receive, send)
                return
        scope["private_demo_authenticated"] = True

        async def protected_send(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [
                    (key, value) for key, value in message.get("headers", [])
                    if key.lower() not in (b"cache-control", b"vary")
                ] + [(b"cache-control", b"no-store"), (b"vary", b"Authorization")]}
            await send(message)

        await self.app(scope, receive, protected_send)
