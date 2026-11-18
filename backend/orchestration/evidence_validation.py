"""Validate runner evidence metadata without trusting arbitrary pass/fail claims.

This is a *candidate* evidence contract, not authenticated ingestion. It does
not verify CI signatures, fetch artifacts, or mark coverage as verified.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .execution_handoff import HandoffReport

Outcome = Literal["passed", "failed", "blocked", "skipped"]


class CandidateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(min_length=1, max_length=128)
    requirement_id: str = Field(min_length=1, max_length=128)
    outcome: Outcome
    evidence_ref: str | None = Field(default=None, max_length=512)


class CandidateEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    handoff: HandoffReport
    results: list[CandidateResult] = Field(default_factory=list)
    revision_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    workflow_run_id: int = Field(gt=0)
    framework: Literal["playwright", "cypress", "selenium"]


class CandidateEvidenceReport(BaseModel):
    candidate_results: int
    passed_candidates: int
    failed_candidates: int
    blocked_candidates: int
    skipped_candidates: int
    provenance_verified: bool = False
    verified_coverage_pct: int = 0
    execution_authorized: bool = False
    warnings: list[str]


def validate_candidate_evidence(request: CandidateEvidenceRequest) -> CandidateEvidenceReport:
    handoff = request.handoff
    if handoff.execution_authorized or handoff.executed_tests or handoff.readiness.ready:
        raise ValueError("Handoff contains unsupported execution claim")
    if handoff.coverage.executable_tests or handoff.coverage.verified_coverage_pct:
        raise ValueError("Handoff contains unsupported verified coverage claim")
    by_scenario = {item.scenario_id: item for item in handoff.artifacts}
    if len(by_scenario) != len(handoff.artifacts):
        raise ValueError("Duplicate scenario in handoff")
    if any(item.framework != request.framework for item in handoff.artifacts):
        raise ValueError("Framework mismatch")
    seen: set[str] = set()
    counts = {name: 0 for name in ("passed", "failed", "blocked", "skipped")}
    for item in request.results:
        if item.scenario_id in seen:
            raise ValueError("Duplicate candidate result")
        seen.add(item.scenario_id)
        scaffold = by_scenario.get(item.scenario_id)
        if scaffold is None or scaffold.requirement_id != item.requirement_id:
            raise ValueError("Candidate result does not match handoff scenario")
        counts[item.outcome] += 1
    return CandidateEvidenceReport(
        candidate_results=len(request.results),
        passed_candidates=counts["passed"], failed_candidates=counts["failed"],
        blocked_candidates=counts["blocked"], skipped_candidates=counts["skipped"],
        warnings=[
            "Candidate outcomes are caller-supplied and NOT verified test results.",
            "Workflow run ID and revision SHA are unverified claims until independently fetched.",
            "No verified coverage or execution authorization is granted.",
        ])
