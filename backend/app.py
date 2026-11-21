import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .drafting import DraftRequest, ProviderError, Scenario, criteria, draft_steps
from .hardening import SecurityHeaders, config_problems, database_reachable, features, warn_on_startup
from .orchestration.router import router as orchestration_router
from .orchestration.writeback import router as writeback_router
from .workspace import router as workspace_router

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 100_000
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
# httpx logs every request URL at INFO. GitHub artifact downloads redirect to signed
# URLs whose query string is a credential, so those URLs must never reach the logs.
for noisy in ("httpx", "httpcore"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_app):
    warn_on_startup()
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
        allowed = os.getenv("REVIEW_ORIGIN", "http://127.0.0.1:4173").encode()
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

if os.getenv('PRIVATE_DEMO_AUTH', 'false').lower() == 'true':
    from .private_demo_auth import PrivateDemoAuth
    app.add_middleware(PrivateDemoAuth)
# Added last, so it wraps every other layer and also secures error and sign-in responses.
app.add_middleware(SecurityHeaders)
app.include_router(orchestration_router)
app.include_router(writeback_router)
app.include_router(workspace_router)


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


app.mount("/", StaticFiles(directory=ROOT / "dist/review", html=True, check_dir=False), name="review")

