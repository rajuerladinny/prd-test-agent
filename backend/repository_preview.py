"""Public, read-only look at a GitHub repository for the test-file preview.

Anyone can paste a public repository link in the demo. The server reads only
public metadata (no token, nothing written, nothing stored): the default branch,
the top-level folders and package.json. From those it suggests where the test
files belong, so the download matches the repository's layout. The browser
then builds the files itself from the approved scenarios.

Safety: fixed host (api.github.com), no redirects, no environment proxies,
same-origin requests only, small responses, and a short in-memory cache so the
demo stays inside GitHub's anonymous rate limit.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .orchestration.github_app import parse_repository

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/repository", tags=["repository-preview"])
API = "https://api.github.com"
CACHE_SECONDS = 900
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()

# Common test folders, in order of preference, per framework.
FOLDERS = {
    "playwright": ["e2e", "tests", "test", "playwright"],
    "cypress": ["cypress/e2e"],
    "selenium": ["tests", "test", "e2e"],
}


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str = Field(min_length=3, max_length=300)


class RepositoryPreview(BaseModel):
    repository: str
    url: str
    description: str | None = None
    default_branch: str
    detected_frameworks: list[str]
    folders: dict[str, str]


def suggest_folders(top_level: set[str], has_cypress_e2e: bool) -> dict[str, str]:
    """Where each framework's files should go, under a prd-test-agent subfolder."""
    out = {}
    for framework, candidates in FOLDERS.items():
        found = next((c for c in candidates if (c == "cypress/e2e" and has_cypress_e2e) or c in top_level), None)
        base = found or ("cypress/e2e" if framework == "cypress" else "tests")
        out[framework] = f"{base}/prd-test-agent"
    return out


def detect_frameworks(package_json: str | None) -> list[str]:
    if not package_json:
        return []
    try:
        data = json.loads(package_json)
    except ValueError:
        return []
    deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})} if isinstance(data, dict) else {}
    found = []
    if "@playwright/test" in deps or "playwright" in deps:
        found.append("playwright")
    if "cypress" in deps:
        found.append("cypress")
    if "selenium-webdriver" in deps:
        found.append("selenium")
    return found


def _allowed_origin(request: Request) -> None:
    allowed = (os.getenv("REVIEW_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL") or "http://127.0.0.1:4173").rstrip("/")
    if request.headers.get("origin") != allowed:
        raise HTTPException(403, "Open the configured review page.")


def _check(response: httpx.Response) -> None:
    if response.status_code == 404:
        raise HTTPException(404, "That repository was not found or is not public. Private repositories need "
                                 "Connect GitHub in your own deployment.")
    if response.status_code in (403, 429):
        raise HTTPException(429, "GitHub's limit for anonymous checks was reached. Try again in a few minutes; "
                                 "you can still download the test files.")
    if response.status_code >= 400:
        raise HTTPException(502, f"GitHub could not be read (HTTP {response.status_code}).")


async def read_repository(repository: str, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    key = repository.lower()
    with _lock:
        hit = _cache.get(key)
        if hit and hit[0] > time.time():
            return hit[1]
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "prd-test-agent-demo"}
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False, trust_env=False, headers=headers,
                                 transport=transport) as client:
        meta = await client.get(f"{API}/repos/{repository}")
        _check(meta)
        info = meta.json()
        if info.get("private"):
            raise HTTPException(404, "That repository is private. Use Connect GitHub in your own deployment.")
        branch = str(info.get("default_branch") or "main")
        root = await client.get(f"{API}/repos/{repository}/contents/", params={"ref": branch})
        _check(root)
        entries = root.json() if isinstance(root.json(), list) else []
        top_level = {str(e.get("name")) for e in entries if e.get("type") == "dir"}
        has_package = any(e.get("name") == "package.json" and e.get("type") == "file" for e in entries)
        has_cypress_e2e = False
        if "cypress" in top_level:
            cy = await client.get(f"{API}/repos/{repository}/contents/cypress", params={"ref": branch})
            if cy.status_code == 200 and isinstance(cy.json(), list):
                has_cypress_e2e = any(e.get("name") == "e2e" and e.get("type") == "dir" for e in cy.json())
        package_json = None
        if has_package:
            pkg = await client.get(f"{API}/repos/{repository}/contents/package.json", params={"ref": branch},
                                   headers={"Accept": "application/vnd.github.raw+json"})
            if pkg.status_code == 200 and len(pkg.content) <= 200_000:
                package_json = pkg.text
    result = RepositoryPreview(
        repository=str(info.get("full_name") or repository),
        url=f"https://github.com/{info.get('full_name') or repository}",
        description=(str(info["description"])[:300] if info.get("description") else None),
        default_branch=branch,
        detected_frameworks=detect_frameworks(package_json),
        folders=suggest_folders(top_level, has_cypress_e2e),
    ).model_dump()
    with _lock:
        if len(_cache) > 500:
            _cache.clear()
        _cache[key] = (time.time() + CACHE_SECONDS, result)
    return result


@router.post("/preview", response_model=RepositoryPreview)
async def preview(payload: PreviewRequest, request: Request):
    """Public metadata of a public repository. No token, nothing written or stored."""
    _allowed_origin(request)
    try:
        repository = parse_repository(payload.repository)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    try:
        return await read_repository(repository)
    except HTTPException:
        raise
    except Exception as exc:
        log.warning("Repository preview failed: %s", type(exc).__name__)
        raise HTTPException(502, "GitHub could not be reached. Try again.") from None
