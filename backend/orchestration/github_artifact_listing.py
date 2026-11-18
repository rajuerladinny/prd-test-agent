"""Read GitHub Actions artifact listing without trusting artifact contents."""
import httpx
from pydantic import BaseModel, ConfigDict, Field
from .github_run_fetch import fetch_github_run_metadata


class ArtifactListing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str
    workflow_run_id: int
    revision_sha: str
    artifact_ids: list[int]
    artifact_names: list[str]
    artifact_contents_verified: bool = False
    execution_results_verified: bool = False


async def list_github_run_artifacts(repository: str, workflow_run_id: int,
                                    expected_sha: str, token: str) -> ArtifactListing:
    # First establish that the run belongs to the expected repository and SHA.
    await fetch_github_run_metadata(repository, workflow_run_id, expected_sha, token)
    url = f"https://api.github.com/repos/{repository}/actions/runs/{workflow_run_id}/artifacts"
    headers = {"Authorization": f"Bearer {token}",
               "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False,
                                 trust_env=False) as client:
        response = await client.get(url, headers=headers, params={"per_page": 100, "page": 1})
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("artifacts"), list):
        raise ValueError("Invalid GitHub artifacts response")
    if data.get("total_count", 0) > 100:
        raise ValueError("Artifact listing exceeds supported single-page limit")
    ids, names = [], []
    for item in data["artifacts"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), int) or item["id"] <= 0:
            raise ValueError("Invalid artifact metadata")
        if item.get("workflow_run", {}).get("id") != workflow_run_id:
            raise ValueError("Artifact belongs to another workflow run")
        if item.get("expired"):
            raise ValueError("Expired workflow artifact")
        name = item.get("name")
        if not isinstance(name, str) or not name or len(name) > 256:
            raise ValueError("Invalid artifact name")
        ids.append(item["id"])
        names.append(name)
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate GitHub artifact ID")
    return ArtifactListing(repository=repository, workflow_run_id=workflow_run_id,
                           revision_sha=expected_sha, artifact_ids=ids, artifact_names=names)
