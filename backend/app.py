import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .drafting import DraftRequest, ProviderError, Scenario, criteria, draft_steps
from .orchestration.router import router as orchestration_router
from .workspace import router as workspace_router

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 100_000
app = FastAPI(title="PRD Test Agent", version="0.3.0")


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
app.include_router(orchestration_router)
app.include_router(workspace_router)


@app.get("/health")
def health():
    return {"status": "ok"}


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

