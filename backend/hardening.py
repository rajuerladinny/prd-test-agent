"""Production safeguards that apply to every response.

- Security headers on every response, without overriding a header a route set.
- A request ID on every response, and one access-log line per request with the
  method, path, status and duration. Request bodies, query strings and
  credentials are never logged.
- A readiness report and startup warnings for unsafe or incomplete settings.
  They say what is wrong, never the values of secrets.
"""
import logging
import os
import re
import time
import uuid

log = logging.getLogger("prd_test_agent")
access = logging.getLogger("prd_test_agent.access")

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
       "frame-ancestors 'none'")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def _enabled(name: str) -> bool:
    return os.getenv(name, "false").lower() == "true"


class SecurityHeaders:
    """ASGI middleware: security headers, request IDs and access logs."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"x-request-id", b"").decode("latin-1")
        # Reuse a well-formed ID from the proxy so logs line up; otherwise make one.
        request_id = supplied if _REQUEST_ID.fullmatch(supplied) else uuid.uuid4().hex
        https = headers.get(b"x-forwarded-proto", b"") == b"https" or scope.get("scheme") == "https"
        started = time.perf_counter()
        status = {"code": 500}

        async def secured_send(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                present = {key.lower() for key, _ in message.get("headers", [])}
                extra = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"x-request-id", request_id.encode()),
                ]
                # FastAPI's interactive API docs load their scripts from a CDN.
                if not scope["path"].startswith(("/docs", "/redoc")):
                    extra.append((b"content-security-policy", CSP.encode()))
                if https:
                    extra.append((b"strict-transport-security", b"max-age=31536000"))
                message = {**message, "headers": list(message.get("headers", []))
                           + [(key, value) for key, value in extra if key not in present]}
            await send(message)

        try:
            await self.app(scope, receive, secured_send)
        finally:
            access.info("%s %s %s %.0fms id=%s", scope["method"], scope["path"], status["code"],
                        (time.perf_counter() - started) * 1000, request_id)


def config_problems() -> list[str]:
    """Settings that are missing or unsafe. Messages never include secret values."""
    problems = []
    if _enabled("PRIVATE_DEMO_AUTH"):
        if not os.getenv("DEMO_USERNAME") or not os.getenv("DEMO_PASSWORD"):
            problems.append("PRIVATE_DEMO_AUTH is on but DEMO_USERNAME or DEMO_PASSWORD is missing.")
        elif len(os.getenv("DEMO_PASSWORD", "")) < 16:
            problems.append("DEMO_PASSWORD is shorter than 16 characters.")
        if not os.getenv("REVIEW_ORIGIN"):
            problems.append("REVIEW_ORIGIN is not set, so browser changes are only accepted from "
                            "http://127.0.0.1:4173.")
    if _enabled("ENABLE_ORCHESTRATION"):
        if not os.getenv("ORCHESTRATION_DATABASE_URL"):
            problems.append("ENABLE_ORCHESTRATION is on but ORCHESTRATION_DATABASE_URL is missing.")
        owner = os.getenv("ORCHESTRATION_API_TOKEN", "")
        runner = os.getenv("ORCHESTRATION_RUNNER_READ_TOKEN", "")
        if not owner and not _enabled("PRIVATE_DEMO_AUTH"):
            problems.append("ENABLE_ORCHESTRATION is on but neither ORCHESTRATION_API_TOKEN nor "
                            "PRIVATE_DEMO_AUTH is configured.")
        if owner and len(owner) < 32:
            problems.append("ORCHESTRATION_API_TOKEN is shorter than 32 characters.")
        if runner and owner and runner == owner:
            problems.append("ORCHESTRATION_RUNNER_READ_TOKEN must differ from ORCHESTRATION_API_TOKEN.")
    if bool(os.getenv("WRITEBACK_GITHUB_TOKEN")) != bool(os.getenv("WRITEBACK_REPOSITORIES", "").strip()):
        problems.append("Set both WRITEBACK_GITHUB_TOKEN and WRITEBACK_REPOSITORIES to enable GitHub writeback.")
    if _enabled("ENABLE_GITHUB_APP"):
        from .orchestration.github_app import config_problems as github_app_problems

        if not _enabled("ENABLE_ORCHESTRATION"):
            problems.append("ENABLE_GITHUB_APP needs ENABLE_ORCHESTRATION (connections are saved in the workspace).")
        if not _enabled("PRIVATE_DEMO_AUTH"):
            problems.append("ENABLE_GITHUB_APP needs PRIVATE_DEMO_AUTH, so GitHub can return to a signed-in browser.")
        missing = github_app_problems()
        if missing:
            problems.append("ENABLE_GITHUB_APP is on but these settings are missing or invalid: "
                            + ", ".join(missing) + ".")
    if bool(os.getenv("OPENAI_API_KEY")) != bool(os.getenv("OPENAI_MODEL")):
        problems.append("Set both OPENAI_API_KEY and OPENAI_MODEL to enable AI-assisted drafting.")
    return problems


def features() -> dict:
    return {
        "private_demo_auth": _enabled("PRIVATE_DEMO_AUTH"),
        "orchestration": _enabled("ENABLE_ORCHESTRATION"),
        "ai_drafting": bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")),
        "github_writeback": bool(os.getenv("WRITEBACK_GITHUB_TOKEN") and os.getenv("WRITEBACK_REPOSITORIES", "").strip()),
        "evidence_verification": bool(os.getenv("GITHUB_ACTIONS_READ_TOKEN") and os.getenv("EVIDENCE_REPOSITORY")),
        "github_app": _enabled("ENABLE_GITHUB_APP"),
    }


def database_reachable() -> bool | None:
    """None when orchestration is off; otherwise whether PostgreSQL answers."""
    if not _enabled("ENABLE_ORCHESTRATION") or not os.getenv("ORCHESTRATION_DATABASE_URL"):
        return None
    try:
        from .orchestration import storage
        with storage.connection() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception as exc:  # report reachability only, never the connection string
        log.warning("Readiness database check failed: %s", type(exc).__name__)
        return False


def warn_on_startup():
    for problem in config_problems():
        log.warning("Configuration: %s", problem)
