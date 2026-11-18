"""Temporary in-process run store; durable PostgreSQL storage is the next increment.

This intentionally does not claim persistence across process restarts.
"""
from threading import RLock
from uuid import UUID, uuid4
from fastapi import HTTPException

from .graph import graph
from .state import Approval, RunStatus, RunView, StartRun

_lock = RLock()
_runs: dict[UUID, RunView] = {}


def start_run(payload: StartRun) -> RunView:
    result = graph.invoke({"prd": payload.prd})
    run = RunView(
        id=uuid4(), framework=payload.framework, repository=payload.repository,
        status=RunStatus(result["status"]),
        requirements=result.get("requirements", []),
        error=result.get("error") or None,
    )
    with _lock:
        _runs[run.id] = run
    return run


def get_run(run_id: UUID) -> RunView:
    with _lock:
        run = _runs.get(run_id)
        if run is None:
            raise HTTPException(404, "Run not found")
        return run.model_copy(deep=True)


def decide(run_id: UUID, approval: Approval) -> RunView:
    with _lock:
        run = _runs.get(run_id)
        if run is None:
            raise HTTPException(404, "Run not found")
        if run.status != RunStatus.AWAITING_APPROVAL:
            raise HTTPException(409, "Run is not awaiting approval")
        updated = run.model_copy(update={
            "status": RunStatus.APPROVED if approval.approved else RunStatus.REJECTED
        })
        _runs[run_id] = updated
        return updated.model_copy(deep=True)
