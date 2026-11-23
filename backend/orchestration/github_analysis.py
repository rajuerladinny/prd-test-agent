"""Read-only, revision-pinned GitHub source analysis.

Public repositories are read anonymously. Private repositories connected
through the GitHub App are read with a short-lived installation token that is
narrowed to that one repository with read-only contents access.
"""
import re
from typing import Literal
from urllib.parse import quote
import httpx
from pydantic import BaseModel, ConfigDict, Field


class RepositoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
    revision: str = Field(pattern=r"^[a-fA-F0-9]{40}$")
    paths: list[str] = Field(min_length=1, max_length=20)


class SourceFile(BaseModel):
    path: str
    revision: str
    content: str


class RepositorySnapshot(BaseModel):
    repository: str
    revision: str
    files: list[SourceFile]
    missing_paths: list[str]


def valid_path(path: str) -> bool:
    if not path or len(path) > 240 or path.startswith("/") or "\\" in path:
        return False
    if any(part in ("", ".", "..") for part in path.split("/")):
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_./@+-]+", path))


async def inspect_public_repository(request: RepositoryRequest, token: str | None = None) -> RepositorySnapshot:
    """Fetch only explicitly selected paths, never execute repository code."""
    if len(set(request.paths)) != len(request.paths):
        raise ValueError("Duplicate file paths")
    if any(not valid_path(path) for path in request.paths):
        raise ValueError("Invalid repository file path")
    files = []
    missing = []
    headers = {"Accept": "application/vnd.github.raw+json", "User-Agent": "prd-test-agent"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=False, trust_env=False,
                                 headers=headers) as client:
        for path in request.paths:
            url = (f"https://api.github.com/repos/{request.repository}/contents/"
                   f"{quote(path, safe='/')}?ref={request.revision}")
            response = await client.get(url)
            if response.status_code == 404:
                missing.append(path)
                continue
            response.raise_for_status()
            if len(response.content) > 250_000:
                raise ValueError(f"Source file exceeds size limit: {path}")
            content_type = response.headers.get("content-type", "")
            if "json" in content_type:
                raise ValueError(f"Expected raw source, received metadata: {path}")
            try:
                source = response.content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Non-text source file: {path}") from exc
            files.append(SourceFile(path=path, revision=request.revision, content=source))
    return RepositorySnapshot(repository=request.repository, revision=request.revision,
                              files=files, missing_paths=missing)
