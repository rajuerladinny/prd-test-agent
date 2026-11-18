"""Feature-flagged, single-team authenticated orchestration API.

Bearer authentication is an interim protection; replace with per-user OIDC/JWT
and tenancy controls before exposing to multiple teams.
"""
import hmac
import os
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException
from .service import decide, get_run, start_run
from .state import Approval, RunView, StartRun

router = APIRouter(prefix="/api/orchestration", tags=["orchestration"])


def require_owner(authorization: str | None = Header(default=None)) -> str:
    if os.getenv("ENABLE_ORCHESTRATION", "false").lower() != "true":
        raise HTTPException(404, "Orchestration is disabled")
    expected = os.getenv("ORCHESTRATION_API_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Orchestration authentication is not configured")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, expected):
        raise HTTPException(401, "Invalid orchestration credentials")
    return "trusted-team"


@router.post("/runs", response_model=RunView, status_code=201)
def create_run(payload: StartRun, owner: str = Depends(require_owner)):
    return start_run(payload, owner)


@router.get("/runs/{run_id}", response_model=RunView)
def read_run(run_id: UUID, owner: str = Depends(require_owner)):
    return get_run(run_id, owner)


@router.post("/runs/{run_id}/approval", response_model=RunView)
def approve_run(run_id: UUID, payload: Approval, owner: str = Depends(require_owner)):
    return decide(run_id, payload, owner)
