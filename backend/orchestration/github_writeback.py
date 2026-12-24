"""Open a draft pull request containing an approved writeback bundle.

Safety rules, each enforced here rather than left to configuration:
- Only api.github.com, no redirects, no environment proxies.
- Only repositories on the operator's allowlist.
- One new branch per bundle; an existing branch is reused only if it already
  holds exactly this bundle's commit tree, so nothing is ever overwritten.
- Files only under qa/prd-test-agent/.
- The pull request is always a draft. This module has no merge, approve,
  force-push or delete operation.
"""
import re
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict

from .writeback_bundle import ROOT, WritebackBundle

API = "https://api.github.com"
_REPO = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*$")
_BRANCH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._/-]{0,99}$")


class WritebackError(Exception):
    """A failure that is safe to show to the user (no tokens or response bodies)."""


class OpenedPullRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: int
    url: str
    head_branch: str
    base_branch: str
    draft: bool
    reused: bool = False


def valid_branch(name: str) -> bool:
    return bool(_BRANCH.fullmatch(name)) and ".." not in name and "//" not in name \
        and not name.endswith(("/", ".lock", ".")) and "@{" not in name


def allowed_repository(repository: str, allowlist: str) -> bool:
    """The allowlist is a comma-separated list of owner/name; matching ignores case."""
    allowed = {item.strip().lower() for item in allowlist.split(",") if item.strip()}
    return repository.lower() in allowed


def _check(response: httpx.Response, action: str) -> dict:
    if response.status_code in (401, 403):
        raise WritebackError(f"GitHub refused to {action}. Check that the app or token still has access to this repository.")
    if response.status_code == 404:
        raise WritebackError(f"GitHub could not find what was needed to {action}.")
    if response.status_code >= 400:
        raise WritebackError(f"GitHub could not {action} (HTTP {response.status_code}).")
    return response.json()


async def open_draft_pull_request(bundle: WritebackBundle, base_branch: str, token: str, allowlist: str,
                                  transport: httpx.AsyncBaseTransport | None = None) -> OpenedPullRequest:
    repository = bundle.repository
    if not _REPO.fullmatch(repository) or any(part in (".", "..") for part in repository.split("/")):
        raise WritebackError("The run's repository is not a valid owner/name")
    if not allowed_repository(repository, allowlist):
        raise WritebackError("This repository is not on the writeback allowlist")
    if not valid_branch(base_branch) or not valid_branch(bundle.head_branch):
        raise WritebackError("Invalid branch name")
    if not token:
        raise WritebackError("No writeback token is configured")
    for item in bundle.files:
        parts = item.path.split("/")
        if not item.path.startswith(ROOT + "/") or any(p in ("", ".", "..") for p in parts):
            raise WritebackError("Bundle files must stay inside " + ROOT)

    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    base = f"{API}/repos/{repository}"
    head_ref = quote(bundle.head_branch, safe="/")
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False, trust_env=False,
                                 headers=headers, transport=transport) as client:
        repo = _check(await client.get(base), "read the repository")
        if str(repo.get("full_name", "")).lower() != repository.lower():
            raise WritebackError("GitHub returned a different repository")
        if repo.get("archived"):
            raise WritebackError("The repository is archived")

        # A pull request for this exact bundle may already exist (an earlier attempt succeeded).
        owner = repository.split("/")[0]
        existing = _check(await client.get(f"{base}/pulls", params={
            "head": f"{owner}:{bundle.head_branch}", "state": "all", "per_page": 5}), "list pull requests")
        if isinstance(existing, list) and existing:
            pr = existing[0]
            return OpenedPullRequest(number=pr["number"], url=pr["html_url"], head_branch=bundle.head_branch,
                                     base_branch=pr["base"]["ref"], draft=bool(pr.get("draft")), reused=True)

        base_ref = _check(await client.get(f"{base}/git/ref/heads/{quote(base_branch, safe='/')}"),
                          f"find the base branch {base_branch}")
        base_sha = base_ref["object"]["sha"]
        base_commit = _check(await client.get(f"{base}/git/commits/{base_sha}"), "read the base commit")
        tree = _check(await client.post(f"{base}/git/trees", json={
            "base_tree": base_commit["tree"]["sha"],
            "tree": [{"path": f.path, "mode": "100644", "type": "blob", "content": f.content}
                     for f in bundle.files]}), "create the file tree")

        branch = await client.get(f"{base}/git/ref/heads/{head_ref}")
        if branch.status_code == 200:
            # Reuse a branch left by an interrupted attempt only if it holds exactly this bundle.
            head_commit = _check(await client.get(f"{base}/git/commits/{branch.json()['object']['sha']}"),
                                 "read the existing branch")
            if head_commit["tree"]["sha"] != tree["sha"]:
                raise WritebackError("A branch with this name already exists with different content")
        elif branch.status_code == 404:
            commit = _check(await client.post(f"{base}/git/commits", json={
                "message": f"Add PRD Test Agent evidence for run {bundle.run_id}\n\n"
                           f"Bundle digest: {bundle.bundle_digest}",
                "tree": tree["sha"], "parents": [base_sha]}), "create the commit")
            _check(await client.post(f"{base}/git/refs", json={
                "ref": f"refs/heads/{bundle.head_branch}", "sha": commit["sha"]}), "create the branch")
        else:
            _check(branch, "check the branch")

        body = "\n".join([
            "Opened by **PRD Test Agent** after a separate human approval of this exact bundle.",
            "",
            f"- Run: `{bundle.run_id}`",
            f"- Bundle digest: `{bundle.bundle_digest}`",
            f"- Requirements approved: {bundle.approved_requirements}",
            f"- Scenarios approved: {bundle.approved_scenarios}",
            f"- Verified evidence receipts: {bundle.verified_reports}",
            f"- Test files added: {sum('/tests/' in f.path for f in bundle.files)} ({bundle.framework})",
            "",
            f"The full report is in `{ROOT}/{bundle.run_id}/README.md`.",
            "",
            "This is a draft. Review it like any other change; it is never merged automatically.",
        ])
        created = await client.post(f"{base}/pulls", json={
            "title": f"PRD Test Agent evidence for run {str(bundle.run_id)[:8]}",
            "head": bundle.head_branch, "base": base_branch, "body": body,
            "draft": True, "maintainer_can_modify": False})
        if created.status_code == 422:
            raise WritebackError("GitHub would not open a draft pull request (HTTP 422). Draft pull requests "
                                 "in private repositories need a paid GitHub plan. The branch "
                                 f"{bundle.head_branch} is ready if you want to open one yourself.")
        pr = _check(created, "open the draft pull request")
        if not pr.get("draft"):
            raise WritebackError("GitHub did not open the pull request as a draft")
        return OpenedPullRequest(number=pr["number"], url=pr["html_url"], head_branch=bundle.head_branch,
                                 base_branch=base_branch, draft=True)
