"""Run-bound nonexecuting handoff; no client-supplied plan or generated code."""
from uuid import UUID
from .scenario_service import plan_for_run
from .scenario_specifications import ReviewedScenario
from .reviewed_code import ReviewedCodeRequest, render_reviewed_code
from .test_generation import Framework
from .execution_handoff import HandoffRequest, HandoffReport, build_handoff


def handoff_for_run(run_id: UUID, owner: str, framework: Framework,
                    specifications: list[ReviewedScenario]) -> HandoffReport:
    plan = plan_for_run(run_id, owner)
    code = render_reviewed_code(ReviewedCodeRequest(
        plan=plan, specifications=specifications, framework=framework))
    return build_handoff(HandoffRequest(
        plan=plan, specifications=specifications, code=code))
