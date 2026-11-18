"""Explicit human-reviewed scenario specification validation.

Validated specifications are metadata; they do not execute code or imply coverage.
"""
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .scenario_planning import ScenarioPlan, ScenarioKind


class ReviewedScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(min_length=1, max_length=80)
    kind: ScenarioKind
    requirement_id: str = Field(pattern=r"^REQ-[0-9]{3,}$")
    preconditions: str = Field(min_length=1, max_length=2000)
    test_input: str = Field(min_length=1, max_length=2000)
    expected_result: str = Field(min_length=1, max_length=2000)
    application_route: str = Field(min_length=1, max_length=500)
    selector_notes: str = Field(min_length=1, max_length=2000)
    reviewer: str = Field(min_length=1, max_length=120)
    approved: bool = False

    @model_validator(mode="after")
    def require_meaningful_fields(self):
        for key in ("preconditions", "test_input", "expected_result",
                    "application_route", "selector_notes", "reviewer"):
            if not getattr(self, key).strip():
                raise ValueError(f"{key} cannot be blank")
        return self


class SpecificationValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: ScenarioPlan
    specifications: list[ReviewedScenario]


class SpecificationValidationReport(BaseModel):
    accepted_scenario_ids: list[str]
    pending_scenario_ids: list[str]
    ready_for_code_generation: bool
    warnings: list[str]


def validate_specifications(request: SpecificationValidationRequest) -> SpecificationValidationReport:
    candidates = {item.scenario_id: item for item in request.plan.scenarios}
    if len(candidates) != len(request.plan.scenarios):
        raise ValueError("Duplicate planned scenario IDs")
    reviewed = {}
    for spec in request.specifications:
        candidate = candidates.get(spec.scenario_id)
        if candidate is None or spec.scenario_id in reviewed:
            raise ValueError("Unknown or duplicate reviewed scenario")
        if spec.requirement_id != candidate.requirement_id or spec.kind != candidate.kind:
            raise ValueError("Reviewed specification does not match planned scenario")
        reviewed[spec.scenario_id] = spec
    accepted = sorted(key for key, value in reviewed.items() if value.approved)
    pending = sorted(set(candidates) - set(accepted))
    return SpecificationValidationReport(
        accepted_scenario_ids=accepted, pending_scenario_ids=pending,
        ready_for_code_generation=bool(candidates) and not pending,
        warnings=["Review approval is caller-provided and not persisted or authenticated per reviewer.",
                  "No executable code or test execution is produced by this validator."])
