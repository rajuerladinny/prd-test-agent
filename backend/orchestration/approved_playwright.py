"""Immutable, owner-scoped approval for one visible-text browser assertion."""
import json
import re
from uuid import UUID
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import storage
from .scenario_service import plan_for_run
from .verified_artifact import evidence_prefix


class TextAssertion(BaseModel):
    """One bounded data-testid text assertion in an approved browser scenario."""
    model_config = ConfigDict(extra="forbid", strict=True)
    test_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    expected_text: str = Field(min_length=1, max_length=1000)

    @field_validator("expected_text")
    @classmethod
    def meaningful_text(cls, text):
        if not text.strip() or text.strip() != text:
            raise ValueError("Use the expected visible text without surrounding whitespace")
        return text


TestId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")]


class ReviewedStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Click(ReviewedStep):
    action: Literal["click"]
    test_id: TestId


class Reload(ReviewedStep):
    action: Literal["reload"]


class ExpectText(ReviewedStep):
    action: Literal["text"]
    test_id: TestId
    expected_text: str = Field(min_length=1, max_length=1000, pattern=r"^\S(?:[\s\S]*\S)?$")


Interaction = Annotated[Click | Reload | ExpectText, Field(discriminator="action")]


class ApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    preview_file: str = Field(min_length=1, max_length=240)
    test_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    expected_text: str = Field(min_length=1, max_length=1000)
    additional_assertions: list[TextAssertion] = Field(default_factory=list, max_length=9)
    interactions: list[Interaction] = Field(default_factory=list, max_length=16)

    @field_validator("preview_file")
    @classmethod
    def static_html(cls, path):
        if not path.endswith(".html") or not all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", part)
                                                for part in path.split("/")):
            raise ValueError("Choose an HTML file within the selected revision")
        return path

    @field_validator("expected_text")
    @classmethod
    def meaningful_text(cls, text):
        if not text.strip() or text.strip() != text:
            raise ValueError("Use the expected visible text without surrounding whitespace")
        return text


def approve_case(run_id: UUID, owner: str, scenario_id: str, payload: ApprovalInput, framework: str = "playwright"):
    if framework not in ("playwright", "cypress", "selenium"):
        raise HTTPException(422, "Unsupported approved execution framework")
    # Only terminal approved runs are eligible; their requirement reviews can no longer change.
    run = storage.read_run(run_id, owner)
    if run.status.value != "approved" or run.framework != framework:
        raise HTTPException(409, "An approved run for the selected framework is required")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*", run.repository or ""):
        raise HTTPException(409, "The run must identify a GitHub repository as owner/name")
    plan = plan_for_run(run_id, owner)
    case = next((s for s in plan.scenarios if s.scenario_id == scenario_id), None)
    if case is None:
        raise HTTPException(422, "Scenario is outside the approved requirement plan")
    snapshot = {**payload.model_dump(), "scenario_id": case.scenario_id, "requirement_id": case.requirement_id,
                "requirement": case.requirement, "objective": case.objective, "repository": run.repository.lower(),
                "run_id": str(run_id), "framework": framework}
    with storage.connection() as conn:
        conn.execute("""INSERT INTO orchestration_scenario_approvals
                     (run_id,scenario_id,revision,snapshot,approved_by) VALUES (%s,%s,%s,%s::jsonb,%s)
                     ON CONFLICT (run_id,scenario_id,revision) DO NOTHING""",
                     (run_id,scenario_id,payload.revision,json.dumps(snapshot),owner))
        saved = conn.execute("""SELECT snapshot FROM orchestration_scenario_approvals
                             WHERE run_id=%s AND scenario_id=%s AND revision=%s AND approved_by=%s""",
                             (run_id,scenario_id,payload.revision,owner)).fetchone()
        if not saved or saved["snapshot"] != snapshot:
            raise HTTPException(409, "A different scenario is already approved for this revision")
    return execution_contract(run_id, snapshot)


def execution_contract(run_id, snapshot):
    return {"scenario": snapshot, "artifact_prefix": evidence_prefix(run_id, snapshot["framework"], [snapshot])}


def read_case(run_id: UUID, owner: str, scenario_id: str, revision: str):
    with storage.connection() as conn:
        row = conn.execute("""SELECT a.snapshot FROM orchestration_scenario_approvals a
                           JOIN orchestration_runs r ON a.run_id=r.id
                           WHERE a.run_id=%s AND a.scenario_id=%s AND a.revision=%s
                           AND a.approved_by=%s AND r.owner_id=%s AND r.status='approved'""",
                           (run_id,scenario_id,revision,owner,owner)).fetchone()
    if row is None:
        raise HTTPException(404, "Approved scenario not found")
    return execution_contract(run_id,row["snapshot"])



def read_case_for_runner(run_id: UUID, scenario_id: str, revision: str):
    """Read only a pre-approved immutable contract using the separate runner credential.

    Authentication is enforced by the router's require_runner dependency.
    The runner identity is not the human approval owner.
    """
    with storage.connection() as conn:
        row = conn.execute("""SELECT a.snapshot FROM orchestration_scenario_approvals a
                           JOIN orchestration_runs r ON a.run_id=r.id
                           WHERE a.run_id=%s AND a.scenario_id=%s AND a.revision=%s
                           AND a.approved_by=r.owner_id AND r.status='approved'""",
                           (run_id, scenario_id, revision)).fetchone()
    if row is None:
        raise HTTPException(404, "Approved scenario not found")
    return execution_contract(run_id, row["snapshot"])


def read_batch_for_runner(run_id: UUID, scenario_ids: list[str], revision: str):
    """Fetch a complete, bounded set of independently approved scenario snapshots.

    A partial set must never be executed. The caller is authenticated by the
    router's separate read-only runner credential.
    """
    if not 1 <= len(scenario_ids) <= 10 or len(set(scenario_ids)) != len(scenario_ids):
        raise HTTPException(422, "Select between one and ten distinct approved scenarios")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise HTTPException(422, "Invalid immutable revision")
    if any(not re.fullmatch(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)", item) for item in scenario_ids):
        raise HTTPException(422, "Invalid planned scenario ID")
    with storage.connection() as conn:
        rows = conn.execute("""SELECT a.scenario_id, a.snapshot
                             FROM orchestration_scenario_approvals a
                             JOIN orchestration_runs r ON a.run_id=r.id
                             WHERE a.run_id=%s AND a.revision=%s
                               AND a.scenario_id=ANY(%s)
                               AND a.approved_by=r.owner_id AND r.status='approved'
                               AND r.data->>'framework'='playwright'""",
                            (run_id, revision, scenario_ids)).fetchall()
    found = {row["scenario_id"]: row["snapshot"] for row in rows}
    if len(found) != len(scenario_ids):
        raise HTTPException(404, "One or more approved scenarios were not found")
    snapshots = [found[item] for item in scenario_ids]
    if any(s.get("scenario_id") != item or s.get("revision") != revision or
           s.get("run_id") != str(run_id) or s.get("framework") != "playwright"
           for item, s in zip(scenario_ids, snapshots, strict=True)):
        raise HTTPException(409, "Approved scenario contract mismatch")
    repos = {s.get("repository") for s in snapshots}
    if len(repos) != 1:
        raise HTTPException(409, "Approved scenarios span multiple repositories")
    return {"scenarios": snapshots,
            "artifact_prefix": evidence_prefix(run_id, "playwright", snapshots)}


def read_framework_batch_for_runner(run_id: UUID, scenario_ids: list[str], revision: str, framework: str, owner: str | None = None):
    """Read immutable, owner-approved snapshots for one explicit browser framework."""
    if framework not in ("cypress", "selenium"):
        raise HTTPException(422, "Unsupported approved execution framework")
    if not 1 <= len(scenario_ids) <= 10 or len(set(scenario_ids)) != len(scenario_ids):
        raise HTTPException(422, "Select between one and ten distinct approved scenarios")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise HTTPException(422, "Invalid immutable revision")
    if any(not isinstance(item, str) or not re.fullmatch(r"REQ-[0-9]{3,}-(POSITIVE|NEGATIVE|EDGE_CASE)", item)
           for item in scenario_ids):
        raise HTTPException(422, "Invalid planned scenario ID")
    with storage.connection() as conn:
        rows = conn.execute("""SELECT a.scenario_id, a.snapshot
                             FROM orchestration_scenario_approvals a
                             JOIN orchestration_runs r ON a.run_id=r.id
                             WHERE a.run_id=%s AND a.revision=%s
                               AND a.scenario_id=ANY(%s)
                               AND a.approved_by=r.owner_id AND r.status='approved'
                               AND r.data->>'framework'=%s
                               AND (%s::text IS NULL OR r.owner_id=%s)""",
                            (run_id, revision, scenario_ids, framework, owner, owner)).fetchall()
    found = {row["scenario_id"]: row["snapshot"] for row in rows}
    if len(found) != len(scenario_ids):
        raise HTTPException(404, "One or more approved scenarios were not found")
    snapshots = [found[item] for item in scenario_ids]
    if any(s.get("scenario_id") != item or s.get("revision") != revision or
           s.get("run_id") != str(run_id) or s.get("framework") != framework
           for item, s in zip(scenario_ids, snapshots, strict=True)):
        raise HTTPException(409, "Approved scenario contract mismatch")
    if len({s.get("repository") for s in snapshots}) != 1:
        raise HTTPException(409, "Approved scenarios span multiple repositories")
    return {"scenarios": snapshots,
            "artifact_prefix": evidence_prefix(run_id, framework, snapshots)}

