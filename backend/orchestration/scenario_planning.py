"""Review-gated scenario planning, not executable test generation.

Do not invent inputs, expected results, selectors, or negative cases from a PRD.
Each scenario records what evidence a reviewer must supply.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .review import ReviewRequest, review_requirements
from .code_traceability import CodeTraceabilityReport

ScenarioKind = Literal["positive", "negative", "edge_case"]


class ScenarioPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review: ReviewRequest
    code_evidence: CodeTraceabilityReport | None = None


class PlannedScenario(BaseModel):
    scenario_id: str
    requirement_id: str
    kind: ScenarioKind
    requirement: str
    source_line: int
    objective: str
    evidence_paths: list[str] = Field(default_factory=list)
    input_data: str | None = None
    expected_result: str | None = None
    executable: bool = False
    review_required: bool = True
    missing_information: list[str]


class ScenarioPlan(BaseModel):
    scenarios: list[PlannedScenario]
    requirements_planned: int
    executable_scenarios: int = 0
    warnings: list[str]


def plan_scenarios(request: ScenarioPlanRequest) -> ScenarioPlan:
    report = review_requirements(request.review)
    if not report.ready_for_generation:
        raise ValueError("Every requirement must be unambiguous and approved")
    evidence_by_id: dict[str, list[str]] = {}
    if request.code_evidence is not None:
        evidence = request.code_evidence
        if evidence.missing_paths:
            raise ValueError("Repository snapshot has missing paths")
        rows = {row.requirement_id: row for row in report.rows}
        seen: set[str] = set()
        for mapping in evidence.mappings:
            row = rows.get(mapping.requirement_id)
            if row is None or mapping.requirement_id in seen:
                raise ValueError("Unexpected or duplicate evidence requirement")
            if mapping.requirement != row.requirement or mapping.source_line != row.source_line:
                raise ValueError("Evidence does not match approved requirement")
            if any(item.revision != evidence.revision for item in mapping.evidence):
                raise ValueError("Evidence revision mismatch")
            seen.add(mapping.requirement_id)
            evidence_by_id[mapping.requirement_id] = sorted({item.path for item in mapping.evidence})
        if seen != set(rows):
            raise ValueError("Evidence does not cover every approved requirement")
    scenarios = []
    objectives = {
        "positive": "Verify the explicitly approved acceptance criterion",
        "negative": "Identify invalid inputs and the expected rejection behavior with a reviewer",
        "edge_case": "Identify boundary values and expected boundary behavior with a reviewer",
    }
    for row in report.rows:
        for kind in ("positive", "negative", "edge_case"):
            missing = ["reviewed test input and preconditions", "observable expected result",
                       "application route and stable selectors"]
            if kind != "positive":
                missing.insert(0, f"explicit {kind.replace('_', ' ')} acceptance criteria")
            scenarios.append(PlannedScenario(
                scenario_id=f"{row.requirement_id}-{kind.upper()}",
                requirement_id=row.requirement_id, kind=kind,
                requirement=row.requirement, source_line=row.source_line,
                objective=objectives[kind],
                evidence_paths=evidence_by_id.get(row.requirement_id, []),
                missing_information=missing))
    return ScenarioPlan(
        scenarios=scenarios, requirements_planned=len(report.rows),
        warnings=["These are review-required scenario candidates, not validated test cases.",
                  "No selectors, inputs, expected results, executions, or coverage claims are fabricated."])
