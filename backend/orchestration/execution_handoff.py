"""Milestone 8: deterministic non-executing execution handoff report.

This is a handoff manifest for the existing pilot runner, not permission to run
arbitrary code. No generated source, commands, or URLs are executed here.
"""
from pydantic import BaseModel, ConfigDict, Field
from .coverage_review import CoverageReviewRequest, CoverageReviewReport, review_coverage
from .execution_readiness import ExecutionReadinessRequest, ExecutionReadinessReport, audit_execution_readiness
from .reviewed_code import ReviewedCodeReport
from .scenario_planning import ScenarioPlan
from .scenario_specifications import ReviewedScenario


class HandoffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: ScenarioPlan
    specifications: list[ReviewedScenario] = Field(default_factory=list)
    code: ReviewedCodeReport


class HandoffArtifact(BaseModel):
    requirement_id: str
    scenario_id: str
    filename: str
    framework: str
    status: str = "skipped_review_required"


class HandoffReport(BaseModel):
    artifacts: list[HandoffArtifact]
    coverage: CoverageReviewReport
    readiness: ExecutionReadinessReport
    execution_authorized: bool = False
    executed_tests: int = 0
    warnings: list[str]


def build_handoff(request: HandoffRequest) -> HandoffReport:
    coverage = review_coverage(CoverageReviewRequest(
        plan=request.plan, specifications=request.specifications, code=request.code))
    readiness = audit_execution_readiness(ExecutionReadinessRequest(report=request.code))
    artifacts = [
        HandoffArtifact(requirement_id=test.requirement_id,
                        scenario_id=test.scenario_id, filename=test.filename,
                        framework=test.framework)
        for test in request.code.generated
    ]
    return HandoffReport(
        artifacts=artifacts, coverage=coverage, readiness=readiness,
        warnings=["Manifest is a preview only; it does not write files or invoke the pilot runner.",
                  "Run-scoped approvals and isolated execution remain separate security gates."])
