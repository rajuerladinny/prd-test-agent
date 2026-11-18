"""Validated requirement review decisions and deterministic traceability."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .prd_analysis import AnalysisReport


class RequirementDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement_id: str = Field(pattern=r"^REQ-[0-9]{3,}$")
    decision: Literal["approved", "rejected", "needs_clarification"]
    reason: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def require_reason_for_nonapproval(self):
        if self.decision != "approved" and not (self.reason or "").strip():
            raise ValueError("A reason is required for rejection or clarification")
        return self


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analysis: AnalysisReport
    decisions: list[RequirementDecision]


class TraceabilityRow(BaseModel):
    requirement_id: str
    source_line: int
    requirement: str
    review_status: Literal["approved", "rejected", "needs_clarification", "pending"]
    test_case_ids: list[str] = Field(default_factory=list)


class ReviewReport(BaseModel):
    rows: list[TraceabilityRow]
    ready_for_generation: bool
    approved_count: int
    pending_count: int


def review_requirements(request: ReviewRequest) -> ReviewReport:
    ids = {requirement.id for requirement in request.analysis.requirements}
    if len(ids) != len(request.analysis.requirements):
        raise ValueError("Requirement IDs must be unique")
    decisions = {}
    for decision in request.decisions:
        if decision.requirement_id not in ids:
            raise ValueError(f"Unknown requirement: {decision.requirement_id}")
        if decision.requirement_id in decisions:
            raise ValueError(f"Duplicate review: {decision.requirement_id}")
        decisions[decision.requirement_id] = decision.decision
    rows = [
        TraceabilityRow(
            requirement_id=item.id, source_line=item.source_line,
            requirement=item.text, review_status=decisions.get(item.id, "pending"),
        )
        for item in request.analysis.requirements
    ]
    approved = sum(row.review_status == "approved" for row in rows)
    pending = sum(row.review_status == "pending" for row in rows)
    ready = (
        bool(rows) and approved == len(rows)
        and request.analysis.coverage_ready
        and all(item.testable for item in request.analysis.requirements)
    )
    return ReviewReport(rows=rows, ready_for_generation=ready,
                        approved_count=approved, pending_count=pending)
