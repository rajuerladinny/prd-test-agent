"""Single-team browser workspace backed by saved orchestration state."""
import json
import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .orchestration import storage
from .orchestration.router import (
    require_owner, get_run, EvidenceSelection, ApprovedFrameworkReportRequest,
    approved_playwright_report, approved_framework_batch_report,
)

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


@router.get("/config")
def configuration():
    return {
        "workspace_enabled": os.getenv("PRIVATE_DEMO_AUTH", "false").lower() == "true"
            and os.getenv("ENABLE_ORCHESTRATION", "false").lower() == "true"
            and bool(os.getenv("ORCHESTRATION_DATABASE_URL")),
        "ai_drafting_configured": bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")),
    }


@router.get("/runs")
def recent_runs(owner: str = Depends(require_owner)):
    with storage.connection() as conn:
        rows = conn.execute("""SELECT data FROM orchestration_runs
                            WHERE owner_id=%s ORDER BY created_at DESC, id DESC LIMIT 20""", (owner,)).fetchall()
    return [storage.decode(row) for row in rows]


@router.get("/runs/{run_id}/approvals")
def saved_approvals(run_id: UUID, owner: str = Depends(require_owner)):
    storage.read_run(run_id, owner)
    with storage.connection() as conn:
        rows = conn.execute("""SELECT a.snapshot, a.approved_at FROM orchestration_scenario_approvals a
                             JOIN orchestration_runs r ON r.id=a.run_id
                             WHERE r.id=%s AND r.owner_id=%s AND a.approved_by=r.owner_id
                             ORDER BY a.approved_at DESC, a.scenario_id LIMIT 100""", (run_id,owner)).fetchall()
    return [{"scenario":row["snapshot"], "approved_at":row["approved_at"]} for row in rows]


@router.get("/runs/{run_id}/reports")
def saved_reports(run_id: UUID, owner: str = Depends(require_owner)):
    storage.read_run(run_id, owner)
    with storage.connection() as conn:
        rows = conn.execute("""SELECT e.scenario_id, e.revision, e.receipt, e.verified_at
                             FROM orchestration_evidence_reports e JOIN orchestration_runs r ON r.id=e.run_id
                             WHERE r.id=%s AND r.owner_id=%s ORDER BY e.verified_at DESC LIMIT 50""",
                             (run_id,owner)).fetchall()
    return rows


class ArtifactInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workflow_run_id: int = Field(gt=0)
    artifact_id: int = Field(gt=0)


@router.post("/runs/{run_id}/scenarios/{scenario_id}/approved/{revision}/report")
async def verify_and_save(run_id: UUID, scenario_id: str, revision: str, payload: ArtifactInput,
                          owner: str = Depends(require_owner)):
    run = get_run(run_id, owner)
    if run.framework == "playwright":
        report = await approved_playwright_report(run_id,scenario_id,revision,
            EvidenceSelection(framework="playwright", **payload.model_dump()),owner)
    else:
        report = await approved_framework_batch_report(run_id,run.framework,revision,
            ApprovedFrameworkReportRequest(scenario_ids=[scenario_id], **payload.model_dump()),owner)
    if not report.artifact_contents_verified:
        raise HTTPException(409, "Artifact verification is incomplete")
    with storage.connection() as conn:
        saved = conn.execute("""INSERT INTO orchestration_evidence_reports
                     (run_id,artifact_id,scenario_id,revision,receipt) VALUES (%s,%s,%s,%s,%s::jsonb)
                     ON CONFLICT (run_id,artifact_id) DO UPDATE
                     SET receipt=EXCLUDED.receipt, verified_at=now()
                     WHERE orchestration_evidence_reports.scenario_id=EXCLUDED.scenario_id
                     AND orchestration_evidence_reports.revision=EXCLUDED.revision
                     RETURNING artifact_id""",
                     (run_id,payload.artifact_id,scenario_id,revision,
                      json.dumps(report.model_dump(mode="json")))).fetchone()
    if saved is None:
        # The artifact is already saved for another scenario or revision of this run.
        # Never report success for a receipt that was not stored.
        raise HTTPException(409, "This artifact is already saved for a different scenario or revision")
    return report
