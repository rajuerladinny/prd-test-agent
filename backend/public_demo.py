"""Public, read-only demo mode (PUBLIC_DEMO=true).

Anyone can open the review screen, load the sample PRD, review and approve the
drafted scenarios, download the plan and read a recorded sample test report.
The private saved workspace and orchestration APIs are not exposed, and drafting
never calls a model provider, so a public visitor cannot spend API credits.
"""
import os

from starlette.responses import JSONResponse

BLOCKED_PREFIXES = ("/api/orchestration", "/api/workspace")


def enabled() -> bool:
    return os.getenv("PUBLIC_DEMO", "false").lower() == "true"


def validate() -> None:
    if enabled() and os.getenv("PRIVATE_DEMO_AUTH", "false").lower() == "true":
        raise RuntimeError("PUBLIC_DEMO and PRIVATE_DEMO_AUTH cannot both be enabled")


class PublicDemoGuard:
    """Hide the private workspace and orchestration APIs from public visitors."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and enabled() and scope["path"].startswith(BLOCKED_PREFIXES):
            await JSONResponse({"detail": "Not available in the public demo."}, 404)(scope, receive, send)
            return
        await self.app(scope, receive, send)
