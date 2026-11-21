"""HTTP Basic gate for a single-owner private demonstration.

Authentication runs at the ASGI boundary, before static files or API routes.
Use only behind a trusted HTTPS-terminating reverse proxy.
"""
import base64
import binascii
import hmac
import os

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
        await self.app(scope, receive, send)
