"""Deterministic execution-readiness audit; never runs generated code."""
from pydantic import BaseModel, ConfigDict, Field
from .reviewed_code import ReviewedCodeReport


class ExecutionReadinessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report: ReviewedCodeReport


class ExecutionReadinessReport(BaseModel):
    ready: bool = False
    executable_count: int = 0
    skipped_count: int = Field(ge=0)
    blockers: list[str]
    warnings: list[str]


def audit_execution_readiness(request: ExecutionReadinessRequest) -> ExecutionReadinessReport:
    report = request.report
    if report.executable_tests != 0:
        raise ValueError("Untrusted report claims executable tests")
    seen: set[str] = set()
    for test in report.generated:
        if test.filename in seen:
            raise ValueError("Duplicate generated test filename")
        seen.add(test.filename)
        if test.framework != report.framework:
            raise ValueError("Mixed test frameworks are not supported")
        if test.executable or not test.review_required:
            raise ValueError("Generated test has unsupported execution state")
        if report.framework == "playwright" and "test.skip(" not in test.content:
            raise ValueError("Missing Playwright skip marker")
        if report.framework == "cypress" and "it.skip(" not in test.content:
            raise ValueError("Missing Cypress skip marker")
        if report.framework == "selenium" and "@pytest.mark.skip(" not in test.content:
            raise ValueError("Missing Selenium skip marker")
    return ExecutionReadinessReport(
        skipped_count=len(report.generated),
        blockers=["Generated code is skipped scaffolding, not reviewed executable tests.",
                  "Execution requires isolated runners, validated dependencies and explicit authorization.",
                  "No test process is started by this audit."],
        warnings=["The skip-marker audit is metadata validation, not a security sandbox.",
                  "Never execute client-supplied code based on this audit."])
