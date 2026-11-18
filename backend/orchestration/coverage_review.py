"""Deterministic Coverage Review Agent: traceability, not inferred execution coverage."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .scenario_planning import ScenarioPlan
from .scenario_specifications import ReviewedScenario, SpecificationValidationRequest, validate_specifications
from .reviewed_code import ReviewedCodeReport


CoverageStatus = Literal["missing", "planned", "reviewed", "scaffolded"]


class CoverageReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: ScenarioPlan
    specifications: list[ReviewedScenario] = Field(default_factory=list)
    code: ReviewedCodeReport | None = None


class CoverageRow(BaseModel):
    requirement_id: str
    source_line: int
    scenario_ids: list[str]
    status: CoverageStatus
    reviewed_scenarios: int
    scaffolded_scenarios: int
    gaps: list[str]


class CoverageReviewReport(BaseModel):
    requirements: list[CoverageRow]
    total_requirements: int
    reviewed_scenarios: int
    scaffolded_scenarios: int
    executable_tests: int = 0
    verified_coverage_pct: int = 0
    ready_for_execution: bool = False
    warnings: list[str]


def review_coverage(request: CoverageReviewRequest) -> CoverageReviewReport:
    plan = request.plan
    candidates = {item.scenario_id: item for item in plan.scenarios}
    if len(candidates) != len(plan.scenarios):
        raise ValueError("Duplicate scenario IDs in plan")
    requirements: dict[str, list] = {}
    for scenario in plan.scenarios:
        requirements.setdefault(scenario.requirement_id, []).append(scenario)
    if plan.requirements_planned != len(requirements):
        raise ValueError("Plan requirement count does not match scenario IDs")
    validation = validate_specifications(SpecificationValidationRequest(
        plan=plan, specifications=request.specifications))
    approved = set(validation.accepted_scenario_ids)
    scaffolded: set[str] = set()
    if request.code is not None:
        if request.code.executable_tests:
            raise ValueError("Cannot attest executable tests from a preview")
        filenames: set[str] = set()
        for test in request.code.generated:
            if test.requirement_id not in requirements:
                raise ValueError("Generated code references unknown requirement")
            if test.framework != request.code.framework or test.executable or not test.review_required:
                raise ValueError("Invalid generated code preview")
            if not test.scenario_id or test.scenario_id not in candidates:
                raise ValueError("Generated code lacks a known scenario ID")
            if candidates[test.scenario_id].requirement_id != test.requirement_id:
                raise ValueError("Generated code scenario and requirement mismatch")
            if test.scenario_id in scaffolded or test.filename in filenames:
                raise ValueError("Duplicate generated scenario or filename")
            filenames.add(test.filename)
            scaffolded.add(test.scenario_id)
    rows = []
    for requirement_id, scenarios in requirements.items():
        ids = [item.scenario_id for item in scenarios]
        reviewed = len(set(ids) & approved)
        gaps = []
        for scenario in scenarios:
            if scenario.scenario_id not in approved:
                gaps.append(f"{scenario.scenario_id}: missing approved scenario specification")
            if scenario.kind != "positive":
                gaps.append(f"{scenario.scenario_id}: reviewer must confirm explicit {scenario.kind} acceptance criteria")
        scaffold_count = len(set(ids) & scaffolded)
        status: CoverageStatus = "scaffolded" if scaffold_count == len(ids) and reviewed == len(ids) else ("reviewed" if reviewed == len(ids) else "planned")
        if not ids:
            status = "missing"
        if request.code is not None:
            gaps.extend(f"{sid}: no linked scaffold" for sid in ids if sid not in scaffolded)
        rows.append(CoverageRow(
            requirement_id=requirement_id, source_line=scenarios[0].source_line,
            scenario_ids=ids, status=status, reviewed_scenarios=reviewed,
            scaffolded_scenarios=scaffold_count, gaps=gaps))
    return CoverageReviewReport(
        requirements=rows, total_requirements=len(rows),
        reviewed_scenarios=len(approved), scaffolded_scenarios=len(scaffolded),
        warnings=["Scenario approval is caller-provided unless verified through a run-bound service.",
                  "Positive, negative and edge-case candidates do not establish PRD coverage.",
                  "No executable tests, observed assertions, or test results have been verified."])
