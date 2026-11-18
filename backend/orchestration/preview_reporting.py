"""Preview reporting for skipped handoffs, not observed test outcomes."""
from pydantic import BaseModel
from .execution_handoff import HandoffReport


class PreviewSummary(BaseModel):
    total_requirements: int
    reviewed_scenarios: int
    scaffolded_scenarios: int
    skipped_artifacts: int
    executed_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    verified_coverage_pct: int = 0
    report_kind: str = "unexecuted_preview"
    warnings: list[str]


def summarize_handoff(handoff: HandoffReport) -> PreviewSummary:
    if handoff.execution_authorized or handoff.executed_tests:
        raise ValueError("Preview cannot contain execution claims")
    if handoff.coverage.executable_tests or handoff.coverage.verified_coverage_pct:
        raise ValueError("Preview cannot claim verified coverage")
    if handoff.readiness.ready or handoff.readiness.executable_count:
        raise ValueError("Preview cannot be marked execution ready")
    return PreviewSummary(
        total_requirements=handoff.coverage.total_requirements,
        reviewed_scenarios=handoff.coverage.reviewed_scenarios,
        scaffolded_scenarios=handoff.coverage.scaffolded_scenarios,
        skipped_artifacts=len(handoff.artifacts),
        warnings=["These counts are preview metadata, not results from a test runner.",
                  "Pass/fail and verified coverage require authenticated, revision-bound execution evidence."])
