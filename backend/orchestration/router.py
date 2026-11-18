"""Feature-flagged API; disabled unless explicitly enabled by the operator."""
import os
from uuid import UUID
from fastapi import APIRouter, HTTPException
from .service import decide, get_run, start_run
from .state import Approval, RunView, StartRun

router = APIRouter(prefix="/api/orchestration", tags=["orchestration"])


def ensure_enabled():
    if os.getenv("ENABLE_ORCHESTRATION", "false").lower() != "true":
        raise HTTPException(404, "Orchestration is disabled")


@router.post("/runs", response_model=RunView, status_code=201)
def create_run(payload: StartRun):
    ensure_enabled()
    return start_run(payload)


@router.get("/runs/{run_id}", response_model=RunView)
def read_run(run_id: UUID):
    ensure_enabled()
    return get_run(run_id)


@router.post("/runs/{run_id}/approval", response_model=RunView)
def approve_run(run_id: UUID, payload: Approval):
    ensure_enabled()
    return decide(run_id, payload)
