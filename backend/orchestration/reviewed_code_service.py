"""Owner-scoped framework preview bound to persisted requirement approvals.

Scenario specifications are still caller supplied and are not persisted reviewer
attestations. This endpoint never executes generated code.
"""
from uuid import UUID
from .scenario_service import plan_for_run
from .scenario_specifications import ReviewedScenario
from .reviewed_code import ReviewedCodeRequest, ReviewedCodeReport, render_reviewed_code
from .test_generation import Framework


def render_for_run(run_id: UUID, owner: str, framework: Framework,
                   specifications: list[ReviewedScenario]) -> ReviewedCodeReport:
    # Rebuild the authoritative plan from the owner-scoped run. Never accept
    # caller-provided requirements, scenario IDs, or repository evidence.
    plan = plan_for_run(run_id, owner)
    return render_reviewed_code(ReviewedCodeRequest(
        plan=plan, specifications=specifications, framework=framework))
