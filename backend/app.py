import html
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, public_demo
from .drafting import DraftRequest, ProviderError, Scenario, criteria, draft_steps
from .hardening import SecurityHeaders, config_problems, database_reachable, features, warn_on_startup
from .orchestration.router import router as orchestration_router
from .orchestration.writeback import router as writeback_router
from .workspace import router as workspace_router
from .github_app_setup import router as github_app_setup_router
from .orchestration.github_app_service import router as github_app_router
from .repository_preview import router as repository_preview_router

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 100_000
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
# httpx logs every request URL at INFO. GitHub artifact downloads redirect to signed
# URLs whose query string is a credential, so those URLs must never reach the logs.
for noisy in ("httpx", "httpcore"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


def setup_workspace_on_start() -> None:
    """Apply the (idempotent) workspace migrations at startup.

    Hosts such as Render's free plan have no shell for running setup by hand.
    Turn off with WORKSPACE_AUTO_SETUP=false. A failure is logged, never fatal:
    /ready then reports the database problem.
    """
    if (os.getenv("ENABLE_ORCHESTRATION", "false").lower() != "true" or not os.getenv("ORCHESTRATION_DATABASE_URL")
            or os.getenv("WORKSPACE_AUTO_SETUP", "true").lower() == "false"):
        return
    try:
        from .setup_workspace import setup
        setup()
    except Exception as exc:  # never log the connection string or error text, which may contain it
        logging.getLogger("prd_test_agent").warning("Workspace setup at startup failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(_app):
    warn_on_startup()
    setup_workspace_on_start()
    yield


app = FastAPI(title="PRD Test Agent", version=__version__, lifespan=lifespan)


class DraftInputGuard:
    """Apply the origin and byte limits before JSON decoding, including streamed requests."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] != "/draft":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        allowed = (os.getenv("REVIEW_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")
                   or "http://127.0.0.1:4173").rstrip("/").encode()
        if headers.get(b"origin") != allowed:
            await PlainTextResponse("Open the configured review page.", 403)(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(chunk) + len(body) > LIMIT:
                await PlainTextResponse("PRD request exceeds 100,000 bytes.", 413)(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break

        async def replay():
            nonlocal body
            if body is not None:
                payload, body = bytes(body), None
                return {"type": "http.request", "body": payload, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


app.add_middleware(DraftInputGuard)
app.add_middleware(public_demo.PublicDemoGuard)
public_demo.validate()

if os.getenv('PRIVATE_DEMO_AUTH', 'false').lower() == 'true':
    from .private_demo_auth import PrivateDemoAuth
    app.add_middleware(PrivateDemoAuth)
# Added last, so it wraps every other layer and also secures error and sign-in responses.
app.add_middleware(SecurityHeaders)
app.include_router(orchestration_router)
app.include_router(writeback_router)
app.include_router(workspace_router)
app.include_router(github_app_setup_router)
app.include_router(github_app_router)
app.include_router(repository_preview_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Which features are configured, and whether they can work. Never returns secret values.

    Behind PRIVATE_DEMO_AUTH this needs the demo sign-in; /health stays the public probe.
    """
    database = database_reachable()
    problems = config_problems()
    body = {"status": "ready" if database is not False else "not_ready", "version": __version__,
            "features": features(), "database_reachable": database, "configuration_problems": problems}
    return JSONResponse(body, status_code=200 if database is not False else 503)


@app.post("/draft", response_model=list[Scenario])
async def draft(payload: DraftRequest):
    try:
        rows = criteria(payload.prd)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if public_demo.enabled():
        return [Scenario(text=text, steps=[]) for text in rows]
    try:
        steps = await draft_steps(rows, payload.context)
    except ProviderError as error:
        raise HTTPException(502, str(error)) from error
    return [Scenario(text=text, steps=actions) for text, actions in zip(rows, steps, strict=True)]


@app.get("/feature.md")
def demo_prd():
    return FileResponse(ROOT / "examples/feature.md", media_type="text/plain")


@app.get("/plan.json")
def demo_plan():
    return FileResponse(ROOT / "examples/plan.json", media_type="application/json")


@app.get("/home-insurance.md")
def insurance_prd():
    return FileResponse(ROOT / "examples/home-insurance.md", media_type="text/plain")


@app.get("/home-insurance-plan.json")
def insurance_plan():
    return FileResponse(ROOT / "examples/home-insurance-plan.json", media_type="application/json")


@app.get("/api/demo")
def demo_info():
    return {"public_demo": public_demo.enabled()}


@app.get("/sample-report.json")
def sample_report():
    return FileResponse(ROOT / "examples/sample-report.json", media_type="application/json")


def public_base_url(request: Request) -> str:
    base = os.getenv("REVIEW_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL") or str(request.base_url)
    return base.rstrip("/")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request):
    page = (ROOT / "dist/review/index.html").read_text(encoding="utf-8")
    return page.replace("__BASE_URL__", html.escape(public_base_url(request), quote=True))


app.mount("/", StaticFiles(directory=ROOT / "dist/review", html=True, check_dir=False), name="review")


