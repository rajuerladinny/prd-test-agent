"""Independent GitHub Actions run retrieval with strict allowlisting.

Fetches run metadata from GitHub's REST API, not from a caller-supplied
receipt. It does not fetch or authenticate test result artifacts.
"""
import ipaddress
import re
import socket
from urllib.parse import urlparse
import httpx
from pydantic import BaseModel, ConfigDict, Field
from .github_provenance import GitHubRunReceipt

_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SHA = re.compile(r"^[0-9a-f]{40}$")


class VerifiedRunMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str
    workflow_run_id: int
    head_sha: str
    event: str
    status: str
    conclusion: str | None
    metadata_fetched_from_github: bool = True
    artifacts_verified: bool = False
    execution_results_verified: bool = False


async def fetch_github_run_metadata(repository: str, workflow_run_id: int,
                                    expected_sha: str, token: str) -> VerifiedRunMetadata:
    if not _REPO.fullmatch(repository) or not _SHA.fullmatch(expected_sha):
        raise ValueError("Invalid repository or immutable revision SHA")
    if workflow_run_id <= 0:
        raise ValueError("Invalid workflow run ID")
    if not token:
        raise ValueError("Server-side GitHub token is required")
    url = f"https://api.github.com/repos/{repository}/actions/runs/{workflow_run_id}"
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False,
                                 trust_env=False) as client:
        response = await client.get(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"})
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Invalid GitHub workflow response")
    actual_repo = (data.get("repository") or {}).get("full_name")
    if not isinstance(actual_repo, str) or actual_repo.lower() != repository.lower():
        raise ValueError("GitHub workflow repository mismatch")
    if data.get("id") != workflow_run_id:
        raise ValueError("GitHub workflow run ID mismatch")
    if data.get("head_sha") != expected_sha:
        raise ValueError("GitHub workflow revision mismatch")
    if data.get("status") != "completed" or data.get("conclusion") not in ("success", "failure"):
        raise ValueError("GitHub workflow is not a completed test outcome")
    return VerifiedRunMetadata(
        repository=actual_repo, workflow_run_id=workflow_run_id,
        head_sha=expected_sha, event=str(data.get("event") or ""),
        status="completed", conclusion=data["conclusion"])
