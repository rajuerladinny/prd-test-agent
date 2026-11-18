"""Orchestration service with durable graph checkpoints and run records."""
import hashlib
from uuid import UUID, uuid4
from .checkpoints import analyze_with_checkpoint, read_checkpoint
from .state import RunStatus, RunView, StartRun, Approval
from . import storage


def start_run(payload: StartRun, owner: str, idempotency_key: str | None = None) -> RunView:
    digest = hashlib.sha256(payload.model_dump_json().encode("utf-8")).hexdigest()
    # Allocate a stable graph thread ID before invoking the graph.
    run_id = uuid4()
    result = analyze_with_checkpoint(run_id, payload.prd)
    run = RunView(
        id=run_id, framework=payload.framework, repository=payload.repository,
        status=RunStatus(result["status"]),
        requirements=result.get("requirements", []),
        error=result.get("error") or None,
    )
    return storage.insert_run(run, owner, idempotency_key, digest if idempotency_key else None)


def get_run(run_id: UUID, owner: str) -> RunView:
    return storage.read_run(run_id, owner)


def get_checkpoint(run_id: UUID, owner: str) -> dict:
    # Enforce ownership before looking up the checkpoint.
    storage.read_run(run_id, owner)
    state = read_checkpoint(run_id)
    return {
        "status": state.get("status"),
        "requirements": state.get("requirements", []),
        "analysis": state.get("analysis", {}),
        "error": state.get("error") or None,
    }


def decide(run_id: UUID, approval: Approval, owner: str) -> RunView:
    return storage.update_approval(run_id, owner, approval.approved)
