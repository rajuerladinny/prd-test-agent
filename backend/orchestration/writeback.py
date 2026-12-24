"""Approval-gated GitHub writeback (architecture step 9).

Three separate steps, each owner-scoped:
1. Preview: build the audit bundle from saved state and show its exact files.
2. Approve: a human approves that exact bundle (by digest) and the base branch.
   This approval is separate from the run approval and the scenario approvals.
3. Open: only an approved, unchanged bundle can become a draft pull request.

The service reserves the approval row before calling GitHub, so concurrent or
repeated requests cannot open two pull requests for the same bundle.
"""
import logging
import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import storage
from .github_writeback import OpenedPullRequest, WritebackError, open_draft_pull_request, valid_branch
from .review_service import read_review
from .router import require_owner
from .writeback_bundle import WritebackBundle, build_bundle

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/orchestration", tags=["writeback"])


class WritebackApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    bundle_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_branch: str = Field(min_length=1, max_length=100)


class WritebackOpen(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    bundle_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class WritebackRecord(BaseModel):
    bundle_digest: str
    repository: str
    base_branch: str
    head_branch: str
    status: str
    approved_at: str
    pull_request_number: int | None = None
    pull_request_url: str | None = None
    error: str | None = None


def writeback_config() -> dict:
    """What the operator has set up, without revealing any secret."""
    from .github_app_service import enabled as app_enabled

    return {
        "token_configured": bool(os.getenv("WRITEBACK_GITHUB_TOKEN")),
        "allowlist_configured": bool(os.getenv("WRITEBACK_REPOSITORIES", "").strip()),
        "github_app_enabled": app_enabled(),
    }


async def _credentials(owner: str, repository: str) -> tuple[str, str]:
    """(token, allowlist) for this repository.

    A repository connected through the GitHub App gets a fresh token narrowed to
    that one repository with contents and pull-request write access. Otherwise the
    operator's server token and allowlist are used, as before.
    """
    from .github_app import OPEN_PULL_REQUEST, GitHubAppError
    from .github_app_service import repository_token

    try:
        app_token = await repository_token(owner, repository, OPEN_PULL_REQUEST)
    except GitHubAppError as exc:
        raise HTTPException(502, str(exc)) from None
    except Exception as exc:
        log.warning("GitHub App token failed: %s", type(exc).__name__)
        raise HTTPException(502, "GitHub could not be reached. Try again.") from None
    if app_token:
        return app_token, repository
    token = os.getenv("WRITEBACK_GITHUB_TOKEN", "")
    allowlist = os.getenv("WRITEBACK_REPOSITORIES", "")
    if not token or not allowlist.strip():
        raise HTTPException(503, f"{repository} is not connected. Use Connect GitHub to give the app access "
                                 "to this repository, then try again.")
    return token, allowlist


def _record(row: dict) -> WritebackRecord:
    return WritebackRecord(**{**row, "approved_at": row["approved_at"].isoformat()
                              if hasattr(row["approved_at"], "isoformat") else str(row["approved_at"])})


def current_bundle(run_id: UUID, owner: str) -> WritebackBundle:
    run = storage.read_run(run_id, owner)
    review = read_review(run_id, owner)
    with storage.connection() as conn:
        approvals = conn.execute("""SELECT a.snapshot FROM orchestration_scenario_approvals a
                                 JOIN orchestration_runs r ON r.id=a.run_id
                                 WHERE r.id=%s AND r.owner_id=%s AND a.approved_by=r.owner_id""",
                                 (run_id, owner)).fetchall()
        reports = conn.execute("""SELECT e.scenario_id, e.revision, e.receipt
                               FROM orchestration_evidence_reports e JOIN orchestration_runs r ON r.id=e.run_id
                               WHERE r.id=%s AND r.owner_id=%s""", (run_id, owner)).fetchall()
    try:
        return build_bundle(run.model_dump(mode="json"), [row.model_dump() for row in review.rows],
                            [{"scenario": row["snapshot"]} for row in approvals], list(reports))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


def list_records(run_id: UUID, owner: str) -> list[WritebackRecord]:
    storage.read_run(run_id, owner)
    with storage.connection() as conn:
        rows = conn.execute("""SELECT w.bundle_digest, w.repository, w.base_branch, w.head_branch, w.status,
                            w.approved_at, w.pull_request_number, w.pull_request_url, w.error
                            FROM orchestration_writebacks w JOIN orchestration_runs r ON r.id=w.run_id
                            WHERE r.id=%s AND r.owner_id=%s ORDER BY w.approved_at DESC LIMIT 20""",
                            (run_id, owner)).fetchall()
    return [_record(row) for row in rows]


def approve(run_id: UUID, owner: str, payload: WritebackApproval) -> WritebackRecord:
    if not valid_branch(payload.base_branch):
        raise HTTPException(422, "Enter a valid base branch name")
    bundle = current_bundle(run_id, owner)
    if bundle.bundle_digest != payload.bundle_digest:
        raise HTTPException(409, "The bundle has changed since you previewed it. Preview it again.")
    with storage.connection() as conn:
        conn.execute("""INSERT INTO orchestration_writebacks
                     (run_id, bundle_digest, repository, base_branch, head_branch, approved_by)
                     VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (run_id, bundle_digest) DO NOTHING""",
                     (run_id, bundle.bundle_digest, bundle.repository, payload.base_branch,
                      bundle.head_branch, owner))
        row = conn.execute("""SELECT bundle_digest, repository, base_branch, head_branch, status, approved_at,
                           pull_request_number, pull_request_url, error FROM orchestration_writebacks
                           WHERE run_id=%s AND bundle_digest=%s AND approved_by=%s""",
                           (run_id, bundle.bundle_digest, owner)).fetchone()
    if row is None:
        raise HTTPException(404, "Run not found")
    if row["base_branch"] != payload.base_branch:
        raise HTTPException(409, f"This bundle is already approved for base branch {row['base_branch']}")
    return _record(row)


async def open_pull_request(run_id: UUID, owner: str, payload: WritebackOpen) -> WritebackRecord:
    bundle = current_bundle(run_id, owner)
    if bundle.bundle_digest != payload.bundle_digest:
        raise HTTPException(409, "The bundle has changed since it was approved. Preview and approve it again.")
    token, allowlist = await _credentials(owner, bundle.repository)

    # Reserve first: only one request may talk to GitHub for this bundle at a time.
    with storage.connection() as conn:
        row = conn.execute("""SELECT status, base_branch,
                           (status='creating' AND updated_at > now() - interval '10 minutes') AS busy
                           FROM orchestration_writebacks
                           WHERE run_id=%s AND bundle_digest=%s AND approved_by=%s FOR UPDATE""",
                           (run_id, bundle.bundle_digest, owner)).fetchone()
        if row is None:
            raise HTTPException(409, "Approve this exact bundle before opening a pull request")
        if row["busy"]:
            # A request stuck for over 10 minutes (for example a crashed worker) may be retried.
            raise HTTPException(409, "A pull request for this bundle is already being opened")
        if row["status"] != "opened":
            conn.execute("""UPDATE orchestration_writebacks SET status='creating', error=NULL, updated_at=now()
                         WHERE run_id=%s AND bundle_digest=%s""", (run_id, bundle.bundle_digest))
        base_branch = row["base_branch"]
        already_open = row["status"] == "opened"
    if already_open:
        return next(r for r in list_records(run_id, owner) if r.bundle_digest == bundle.bundle_digest)

    try:
        opened: OpenedPullRequest = await open_draft_pull_request(bundle, base_branch, token, allowlist)
    except WritebackError as exc:
        _finish(run_id, bundle.bundle_digest, "failed", error=str(exc))
        raise HTTPException(502, str(exc)) from None
    except Exception as exc:  # network errors and the like: record the type, never the details
        log.warning("Writeback failed: %s", type(exc).__name__)
        _finish(run_id, bundle.bundle_digest, "failed", error="GitHub could not be reached. Try again.")
        raise HTTPException(502, "GitHub could not be reached. Try again.") from None
    _finish(run_id, bundle.bundle_digest, "opened", number=opened.number, url=opened.url)
    return next(r for r in list_records(run_id, owner) if r.bundle_digest == bundle.bundle_digest)


def _finish(run_id: UUID, digest: str, status: str, error: str | None = None,
            number: int | None = None, url: str | None = None):
    with storage.connection() as conn:
        conn.execute("""UPDATE orchestration_writebacks SET status=%s, error=%s, pull_request_number=%s,
                     pull_request_url=%s, updated_at=now() WHERE run_id=%s AND bundle_digest=%s""",
                     (status, error, number, url, run_id, digest))


@router.get("/writeback/config")
def get_config(owner: str = Depends(require_owner)):
    return writeback_config()


@router.get("/runs/{run_id}/writeback/preview", response_model=WritebackBundle)
def preview(run_id: UUID, owner: str = Depends(require_owner)):
    """The exact files a pull request would contain. Changes nothing."""
    return current_bundle(run_id, owner)


@router.get("/runs/{run_id}/writeback", response_model=list[WritebackRecord])
def records(run_id: UUID, owner: str = Depends(require_owner)):
    return list_records(run_id, owner)


@router.post("/runs/{run_id}/writeback/approval", response_model=WritebackRecord)
def approve_bundle(run_id: UUID, payload: WritebackApproval, owner: str = Depends(require_owner)):
    """Separate human approval of one exact bundle and base branch."""
    return approve(run_id, owner, payload)


@router.post("/runs/{run_id}/writeback/pull-request", response_model=WritebackRecord)
async def open_bundle_pull_request(run_id: UUID, payload: WritebackOpen, owner: str = Depends(require_owner)):
    """Open a draft pull request for an approved, unchanged bundle. Never merges."""
    return await open_pull_request(run_id, owner, payload)
