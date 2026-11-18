"""Orchestration service: deterministic graph, durable records and approvals."""
import hashlib
from uuid import UUID, uuid4
from .graph import graph
from .state import RunStatus, RunView, StartRun, Approval
from . import storage


def start_run(payload: StartRun, owner: str, idempotency_key: str | None = None) -> RunView:
    digest = hashlib.sha256(payload.model_dump_json().encode("utf-8")).hexdigest()
    result = graph.invoke({"prd": payload.prd})
    run = RunView(
        id=uuid4(), framework=payload.framework, repository=payload.repository,
        status=RunStatus(result["status"]),
        requirements=result.get("requirements", []),
        error=result.get("error") or None,
    )
    return storage.insert_run(run, owner, idempotency_key, digest if idempotency_key else None)


def get_run(run_id: UUID, owner: str) -> RunView:
    return storage.read_run(run_id, owner)


def decide(run_id: UUID, approval: Approval, owner: str) -> RunView:
    return storage.update_approval(run_id, owner, approval.approved)
