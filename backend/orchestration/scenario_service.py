"""Run-scoped scenario planning using persisted, owner-scoped approval decisions."""
from uuid import UUID
from fastapi import HTTPException
from . import storage
from .service import get_checkpoint
from .prd_analysis import AnalysisReport
from .review import ReviewRequest, RequirementDecision
from .scenario_planning import ScenarioPlan, ScenarioPlanRequest, plan_scenarios


def plan_for_run(run_id: UUID, owner: str) -> ScenarioPlan:
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    with storage.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM orchestration_runs WHERE id = %s AND owner_id = %s FOR UPDATE",
                (run_id, owner))
            run = cur.fetchone()
            if run is None:
                raise HTTPException(404, "Run not found")
            if run["status"] not in ("awaiting_approval", "approved"):
                raise HTTPException(409, "Run is not eligible for scenario planning")
            cur.execute(
                """SELECT requirement_id, decision, reason
                   FROM orchestration_requirement_reviews
                   WHERE run_id = %s ORDER BY requirement_id""", (run_id,))
            decisions = [RequirementDecision(**row) for row in cur.fetchall()]
            try:
                return plan_scenarios(ScenarioPlanRequest(
                    review=ReviewRequest(analysis=analysis, decisions=decisions)))
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc
