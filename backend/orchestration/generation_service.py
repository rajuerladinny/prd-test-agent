"""Generate templates only from the owner-scoped, persisted requirement review."""
from uuid import UUID
from fastapi import HTTPException
from .review_service import read_review
from .service import get_checkpoint, get_run
from .prd_analysis import AnalysisReport
from .review import ReviewRequest, RequirementDecision
from .test_generation import Framework, TestGenerationRequest, TestGenerationReport, generate_tests
from . import storage


def generate_for_run(run_id: UUID, owner: str, framework: Framework) -> TestGenerationReport:
    # Both reads are owner-scoped; the client cannot submit arbitrary approvals.
    run = get_run(run_id, owner)
    if run.status.value not in ("awaiting_approval", "approved"):
        raise HTTPException(409, "Run is not eligible for test generation")
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    # Recheck the stored review; no approval decisions are accepted in this request.
    report = read_review(run_id, owner)
    if not report.ready_for_generation:
        raise HTTPException(409, "Persisted requirement approvals are incomplete")
    # Construct validated decisions from persisted statuses only.
    decisions = [
        RequirementDecision(requirement_id=row.requirement_id, decision=row.review_status)
        for row in report.rows if row.review_status == "approved"
    ]
    try:
        return generate_tests(TestGenerationRequest(
            review=ReviewRequest(analysis=analysis, decisions=decisions),
            framework=framework))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
