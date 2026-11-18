"""Run-bound coverage review based on persisted requirement decisions."""
from uuid import UUID
from .scenario_service import plan_for_run
from .scenario_specifications import ReviewedScenario
from .coverage_review import CoverageReviewRequest, CoverageReviewReport, review_coverage


def review_for_run(run_id: UUID, owner: str,
                   specifications: list[ReviewedScenario]) -> CoverageReviewReport:
    # Owner-scoped lookup and persisted requirement decisions are authoritative.
    # Scenario reviewer approvals are still caller supplied, not authenticated.
    plan = plan_for_run(run_id, owner)
    return review_coverage(CoverageReviewRequest(
        plan=plan, specifications=specifications))
