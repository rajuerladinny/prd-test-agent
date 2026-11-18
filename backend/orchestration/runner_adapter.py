"""Safe runner-adapter contract: handoff is never executable by default.

The existing pilot runner consumes independently reviewed step plans, not the
skipped source templates emitted by the multi-agent preview.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .execution_handoff import HandoffReport

RunnerEngine = Literal["playwright", "cypress", "selenium"]


class RunnerAdapterDecision(BaseModel):
    engine: RunnerEngine
    accepted: bool = False
    can_dispatch: bool = False
    source: str = "multi_agent_skipped_scaffold"
    blockers: list[str]
    scenario_ids: list[str]
    warnings: list[str]


def inspect_runner_handoff(handoff: HandoffReport, engine: RunnerEngine) -> RunnerAdapterDecision:
    """Check metadata without interpreting or executing untrusted test content."""
    if any(item.framework != engine for item in handoff.artifacts):
        raise ValueError("Runner framework does not match handoff artifacts")
    ids = [item.scenario_id for item in handoff.artifacts]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate scenario ID in runner handoff")
    if handoff.execution_authorized or handoff.executed_tests or handoff.readiness.ready:
        raise ValueError("Preview cannot claim runner authorization or execution")
    if handoff.coverage.verified_coverage_pct or handoff.coverage.executable_tests:
        raise ValueError("Preview cannot claim verified coverage or executable tests")
    return RunnerAdapterDecision(
        engine=engine, scenario_ids=ids,
        blockers=[
            "Scaffold is skipped and not a reviewed executable step plan.",
            "Independent approval, validated selectors and assertions are required.",
            "Runner dispatch requires an isolated, revision-bound job with explicit authorization.",
        ],
        warnings=["No runner process or network request was initiated."])
