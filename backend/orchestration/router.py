"""Feature-flagged single-team orchestration API (not public multi-tenant auth)."""
import hmac
import os
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from .service import decide, get_run, get_checkpoint, start_run
from .state import Approval, RunView, StartRun
from .prd_analysis import AnalysisReport, analyze_prd
from .review import ReviewRequest, ReviewReport, RequirementDecision, review_requirements
from .review_service import read_review, save_review
from pydantic import BaseModel, ConfigDict, Field
from .github_analysis import RepositoryRequest, RepositorySnapshot, inspect_public_repository
from .code_traceability import CodeTraceabilityReport, map_requirements_to_code

router = APIRouter(prefix="/api/orchestration", tags=["orchestration"])


def require_owner(authorization: str | None = Header(default=None), request: Request = None) -> str:
    if os.getenv("ENABLE_ORCHESTRATION", "false").lower() != "true":
        raise HTTPException(404, "Orchestration is disabled")
    if request is not None and request.scope.get("private_demo_authenticated") is True:
        return "trusted-team"
    expected = os.getenv("ORCHESTRATION_API_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Orchestration authentication is not configured")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, expected):
        raise HTTPException(401, "Invalid orchestration credentials")
    return "trusted-team"


from .test_generation import TestGenerationRequest, TestGenerationReport, Framework, generate_tests


@router.post("/tests/generate", response_model=TestGenerationReport)
def generate_test_scaffolds(payload: TestGenerationRequest, owner: str = Depends(require_owner)):
    """Generate skipped test templates only after explicit requirement review."""
    try:
        return generate_tests(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc



from .scenario_planning import ScenarioPlanRequest, ScenarioPlan, plan_scenarios


@router.post("/scenarios/plan", response_model=ScenarioPlan)
def preview_scenario_plan(payload: ScenarioPlanRequest, owner: str = Depends(require_owner)):
    """Preview review-required scenario candidates without execution or writes."""
    try:
        return plan_scenarios(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/runs/{run_id}/scenarios/plan", response_model=ScenarioPlan)
def plan_run_scenarios(run_id: UUID, owner: str = Depends(require_owner)):
    """Plan from owner-scoped, persisted requirement approvals only."""
    from .scenario_service import plan_for_run
    return plan_for_run(run_id, owner)


from .scenario_specifications import (SpecificationValidationRequest,
    SpecificationValidationReport, validate_specifications)


@router.post("/scenarios/specifications/validate", response_model=SpecificationValidationReport)
def validate_scenario_specs(payload: SpecificationValidationRequest,
                            owner: str = Depends(require_owner)):
    """Validate human-authored scenario specs; does not persist reviewer approval."""
    try:
        return validate_specifications(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .reviewed_code import ReviewedCodeRequest, ReviewedCodeReport, render_reviewed_code
from .scenario_specifications import ReviewedScenario


@router.post("/scenarios/code/preview", response_model=ReviewedCodeReport)
def preview_reviewed_code(payload: ReviewedCodeRequest,
                          owner: str = Depends(require_owner)):
    """Return skipped framework templates from reviewed scenario specifications."""
    try:
        return render_reviewed_code(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class RunReviewedCodeRequest(BaseModel):
    framework: Framework
    specifications: list[ReviewedScenario]


@router.post("/runs/{run_id}/scenarios/code/preview", response_model=ReviewedCodeReport)
def preview_run_reviewed_code(run_id: UUID, payload: RunReviewedCodeRequest,
                              owner: str = Depends(require_owner)):
    """Reconstruct the scenario plan from persisted requirement approvals."""
    from .reviewed_code_service import render_for_run
    try:
        return render_for_run(run_id, owner, payload.framework, payload.specifications)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .execution_readiness import (ExecutionReadinessRequest,
    ExecutionReadinessReport, audit_execution_readiness)


@router.post("/scenarios/execution/readiness", response_model=ExecutionReadinessReport)
def check_execution_readiness(payload: ExecutionReadinessRequest,
                              owner: str = Depends(require_owner)):
    """Audit skipped templates; this endpoint never launches tests."""
    try:
        return audit_execution_readiness(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .coverage_review import CoverageReviewRequest, CoverageReviewReport, review_coverage


@router.post("/coverage/review", response_model=CoverageReviewReport)
def preview_coverage_review(payload: CoverageReviewRequest,
                            owner: str = Depends(require_owner)):
    """Review traceability gaps without claiming observed test coverage."""
    try:
        return review_coverage(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class RunCoverageReviewRequest(BaseModel):
    specifications: list[ReviewedScenario] = Field(default_factory=list)


@router.post("/runs/{run_id}/coverage/review", response_model=CoverageReviewReport)
def review_run_coverage(run_id: UUID, payload: RunCoverageReviewRequest,
                        owner: str = Depends(require_owner)):
    """Review coverage gaps using owner-scoped persisted requirement approvals."""
    from .coverage_service import review_for_run
    try:
        return review_for_run(run_id, owner, payload.specifications)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .execution_handoff import HandoffRequest, HandoffReport, build_handoff


@router.post("/execution/handoff/preview", response_model=HandoffReport)
def preview_execution_handoff(payload: HandoffRequest,
                              owner: str = Depends(require_owner)):
    """Produce a non-executing handoff report, never invoke a runner."""
    try:
        return build_handoff(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class RunHandoffRequest(BaseModel):
    framework: Framework
    specifications: list[ReviewedScenario]


@router.post("/runs/{run_id}/execution/handoff/preview", response_model=HandoffReport)
def preview_run_handoff(run_id: UUID, payload: RunHandoffRequest,
                        owner: str = Depends(require_owner)):
    """Build handoff from persisted run and server-generated skipped scaffolds."""
    from .handoff_service import handoff_for_run
    try:
        return handoff_for_run(run_id, owner, payload.framework, payload.specifications)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .runner_adapter import RunnerEngine, RunnerAdapterDecision, inspect_runner_handoff
from .preview_reporting import PreviewSummary, summarize_handoff


class RunnerHandoffInspectionRequest(BaseModel):
    handoff: HandoffReport
    engine: RunnerEngine


@router.post("/execution/handoff/inspect", response_model=RunnerAdapterDecision)
def inspect_handoff(payload: RunnerHandoffInspectionRequest,
                    owner: str = Depends(require_owner)):
    """Inspect handoff without dispatching a runner."""
    try:
        return inspect_runner_handoff(payload.handoff, payload.engine)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/execution/handoff/report/preview", response_model=PreviewSummary)
def preview_handoff_report(payload: HandoffReport,
                           owner: str = Depends(require_owner)):
    """Summarize unexecuted scaffold metadata only."""
    try:
        return summarize_handoff(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/runs/{run_id}/execution/handoff/inspect", response_model=RunnerAdapterDecision)
def inspect_run_handoff(run_id: UUID, payload: RunHandoffRequest,
                        owner: str = Depends(require_owner)):
    """Rebuild run-scoped preview before inspecting runner compatibility."""
    from .handoff_service import handoff_for_run
    try:
        handoff = handoff_for_run(run_id, owner, payload.framework, payload.specifications)
        return inspect_runner_handoff(handoff, payload.framework)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/runs/{run_id}/execution/handoff/report/preview", response_model=PreviewSummary)
def preview_run_handoff_report(run_id: UUID, payload: RunHandoffRequest,
                               owner: str = Depends(require_owner)):
    """Report only server-derived, owner-scoped preview metadata."""
    from .handoff_service import handoff_for_run
    try:
        handoff = handoff_for_run(run_id, owner, payload.framework, payload.specifications)
        return summarize_handoff(handoff)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .evidence_validation import (CandidateEvidenceRequest, CandidateEvidenceReport,
    validate_candidate_evidence)


@router.post("/execution/evidence/candidates/validate", response_model=CandidateEvidenceReport)
def validate_execution_evidence_candidates(payload: CandidateEvidenceRequest,
                                           owner: str = Depends(require_owner)):
    """Validate untrusted result metadata; never certify CI provenance."""
    try:
        return validate_candidate_evidence(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .github_provenance import (ProvenanceMatchRequest, ProvenanceMatchReport,
    match_provenance_metadata)


@router.post("/execution/evidence/provenance/match", response_model=ProvenanceMatchReport)
def match_candidate_provenance(payload: ProvenanceMatchRequest,
                               owner: str = Depends(require_owner)):
    """Compare caller-supplied metadata; does not independently verify GitHub."""
    try:
        return match_provenance_metadata(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


from .github_run_fetch import VerifiedRunMetadata, fetch_github_run_metadata


class FetchGitHubRunRequest(BaseModel):
    repository: str = Field(min_length=3, max_length=200)
    workflow_run_id: int = Field(gt=0)
    expected_sha: str = Field(pattern=r"^[0-9a-f]{40}$")


@router.post("/execution/evidence/github-run/inspect", response_model=VerifiedRunMetadata)
async def inspect_github_run(payload: FetchGitHubRunRequest,
                             owner: str = Depends(require_owner)):
    """Server-fetch workflow metadata; never certify artifacts or test results."""
    import httpx
    token = os.getenv("GITHUB_ACTIONS_READ_TOKEN", "")
    if not token:
        raise HTTPException(503, "GitHub Actions read token is not configured")
    try:
        return await fetch_github_run_metadata(
            payload.repository, payload.workflow_run_id, payload.expected_sha, token)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, "GitHub workflow metadata request failed") from exc
    except httpx.RequestError as exc:
        raise HTTPException(502, "GitHub workflow metadata unavailable") from exc


from .github_artifact_listing import ArtifactListing, list_github_run_artifacts


@router.post("/execution/evidence/github-run/artifacts/inspect", response_model=ArtifactListing)
async def inspect_github_run_artifacts(payload: FetchGitHubRunRequest,
                                       owner: str = Depends(require_owner)):
    """Fetch artifact listing; do not certify artifact contents or results."""
    import httpx
    token = os.getenv("GITHUB_ACTIONS_READ_TOKEN", "")
    if not token:
        raise HTTPException(503, "GitHub Actions read token is not configured")
    try:
        return await list_github_run_artifacts(
            payload.repository, payload.workflow_run_id, payload.expected_sha, token)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (httpx.HTTPStatusError, httpx.RequestError) as exc:
        raise HTTPException(502, "GitHub artifact metadata unavailable") from exc


class VerifiedRepositoryGenerationRequest(BaseModel):
    framework: Framework
    repository: RepositoryRequest


@router.post("/runs/{run_id}/tests/generate-from-repository", response_model=TestGenerationReport)
async def generate_tests_from_verified_repository(run_id: UUID,
        payload: VerifiedRepositoryGenerationRequest, owner: str = Depends(require_owner)):
    """Server-fetch public GitHub sources at an immutable revision before generation."""
    from .generation_service import generate_with_verified_repository
    return await generate_with_verified_repository(run_id, owner, payload.framework, payload.repository)


class RunTestGenerationRequest(BaseModel):
    framework: Framework


@router.post("/runs/{run_id}/tests/generate", response_model=TestGenerationReport)
def generate_tests_for_run(run_id: UUID, payload: RunTestGenerationRequest,
                           owner: str = Depends(require_owner)):
    """Use server-side checkpoint and persisted decisions, never client approvals."""
    from .generation_service import generate_for_run
    return generate_for_run(run_id, owner, payload.framework)


class CodeTraceabilityRequest(BaseModel):
    analysis: AnalysisReport
    snapshot: RepositorySnapshot


@router.post("/repository/traceability", response_model=CodeTraceabilityReport)
def code_traceability(payload: CodeTraceabilityRequest, owner: str = Depends(require_owner)):
    """Generate candidate source evidence without asserting test coverage."""
    try:
        return map_requirements_to_code(payload.analysis, payload.snapshot)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/repository/inspect", response_model=RepositorySnapshot)
async def inspect_repository(payload: RepositoryRequest, owner: str = Depends(require_owner)):
    """Read-only inspection of selected paths (private repos only if connected through the GitHub App)."""
    from .generation_service import read_token

    try:
        return await inspect_public_repository(payload, await read_token(owner, payload.repository))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/analysis", response_model=AnalysisReport)
def analyze_document(payload: StartRun, owner: str = Depends(require_owner)):
    """Preview extracted requirements without creating a run or writing checkpoints."""
    try:
        return analyze_prd(payload.prd)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/analysis/review", response_model=ReviewReport)
def preview_requirement_review(payload: ReviewRequest, owner: str = Depends(require_owner)):
    """Validate decisions and preview the generation gate; does not persist approvals."""
    try:
        return review_requirements(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class SaveReviewRequest(BaseModel):
    decisions: list[RequirementDecision] = Field(default_factory=list)


@router.put("/runs/{run_id}/requirements/review", response_model=ReviewReport)
def persist_requirement_review(run_id: UUID, payload: SaveReviewRequest,
                               owner: str = Depends(require_owner)):
    return save_review(run_id, owner, payload.decisions)


@router.get("/runs/{run_id}/requirements/review", response_model=ReviewReport)
def retrieve_requirement_review(run_id: UUID, owner: str = Depends(require_owner)):
    return read_review(run_id, owner)


@router.post("/runs", response_model=RunView, status_code=201)
def create_run(
    payload: StartRun,
    owner: str = Depends(require_owner),
    idempotency_key: str | None = Header(default=None, min_length=1, max_length=128, alias="Idempotency-Key"),
):
    return start_run(payload, owner, idempotency_key)


@router.get("/runs/{run_id}", response_model=RunView)
def read_run(run_id: UUID, owner: str = Depends(require_owner)):
    return get_run(run_id, owner)


@router.get("/runs/{run_id}/checkpoint")
def checkpoint(run_id: UUID, owner: str = Depends(require_owner)):
    return get_checkpoint(run_id, owner)


@router.post("/runs/{run_id}/approval", response_model=RunView)
def approve_run(run_id: UUID, payload: Approval, owner: str = Depends(require_owner)):
    return decide(run_id, payload, owner)


from .scenario_service import plan_for_run
from .verified_artifact import EvidenceSelection, Producer, VerifiedArtifactReport, evidence_prefix, verified_artifact


@router.get("/runs/{run_id}/execution/evidence/contract")
def evidence_contract(run_id: UUID, framework: Framework, owner: str = Depends(require_owner)):
    scenarios = [row.model_dump(mode="json") for row in plan_for_run(run_id, owner).scenarios]
    return {"artifact_name_prefix": evidence_prefix(run_id, framework, scenarios),
            "scenario_requirements": {s["scenario_id"]: s["requirement_id"] for s in scenarios}}


@router.post("/runs/{run_id}/execution/evidence/report", response_model=VerifiedArtifactReport)
async def report_from_artifact(run_id: UUID, payload: EvidenceSelection, owner: str = Depends(require_owner)):
    import httpx
    from pydantic import ValidationError
    plan = plan_for_run(run_id, owner)
    token = os.getenv("GITHUB_ACTIONS_READ_TOKEN")
    if not token:
        raise HTTPException(503, "GitHub Actions read token is not configured")
    try:
        producer = Producer.configured()
    except ValidationError:
        raise HTTPException(503, "Trusted evidence producer is not configured") from None
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
            return await verified_artifact(client, producer, token, run_id, payload,
                [row.model_dump(mode="json") for row in plan.scenarios])
    except (httpx.HTTPError, TimeoutError):
        raise HTTPException(502, "Unable to retrieve GitHub evidence") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


from .approved_playwright import ApprovalInput, approve_case, read_case, read_case_for_runner, read_batch_for_runner, read_framework_batch_for_runner


@router.put("/runs/{run_id}/playwright/{scenario_id}/approval")
def approve_playwright_case(run_id: UUID, scenario_id: str, payload: ApprovalInput,
                            owner: str = Depends(require_owner)):
    return approve_case(run_id, owner, scenario_id, payload)


def require_runner(authorization: str | None = Header(default=None)):
    expected = os.getenv("ORCHESTRATION_RUNNER_READ_TOKEN", "")
    api_token = os.getenv("ORCHESTRATION_API_TOKEN", "")
    if os.getenv("ENABLE_ORCHESTRATION", "false").lower() != "true":
        raise HTTPException(404, "Orchestration is disabled")
    if not expected or hmac.compare_digest(expected, api_token):
        raise HTTPException(503, "Configure a distinct read-only runner credential")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token, expected):
        raise HTTPException(401, "Invalid runner credential")
    return "trusted-team"


@router.get("/runs/{run_id}/playwright/{scenario_id}/approved/{revision}")
def export_playwright_case(run_id: UUID, scenario_id: str, revision: str,
                           owner: str = Depends(require_runner)):
    return read_case_for_runner(run_id, scenario_id, revision)


@router.post("/runs/{run_id}/playwright/{scenario_id}/approved/{revision}/report",
             response_model=VerifiedArtifactReport)
async def approved_playwright_report(run_id: UUID, scenario_id: str, revision: str, payload: EvidenceSelection,
                                     owner: str = Depends(require_owner)):
    import httpx
    from pydantic import ValidationError
    contract = read_case(run_id, owner, scenario_id, revision)
    token = os.getenv("GITHUB_ACTIONS_READ_TOKEN")
    if not token:
        raise HTTPException(503, "GitHub evidence retrieval is not configured")
    try:
        pin = Producer.configured()
    except ValidationError:
        raise HTTPException(503, "Configure a trusted Playwright producer") from None
    case = contract["scenario"]
    if (payload.framework != "playwright" or revision != pin.revision or
            case["repository"] != pin.repository.lower()):
        raise HTTPException(422, "Evidence is outside the approved repository, revision or framework")
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
            report = await verified_artifact(client, pin, token, run_id, payload, [case])
    except (httpx.HTTPError, TimeoutError):
        raise HTTPException(502, "Unable to retrieve GitHub evidence") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    # This endpoint's producer pin must identify the approved-case runner.
    return report.model_copy(update={"generated_test_execution_verified":
        sum(report.producer_reported_outcomes[k] for k in ("passed", "failed")) == 1})


class ApprovedBatchSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scenario_ids: list[str] = Field(min_length=1, max_length=10)


@router.post("/runs/{run_id}/playwright/approved-batch/{revision}")
def export_approved_playwright_batch(run_id: UUID, revision: str,
                                   payload: ApprovedBatchSelection,
                                   owner: str = Depends(require_runner)):
    """Export only a complete set of independently approved immutable contracts."""
    return read_batch_for_runner(run_id, payload.scenario_ids, revision)


@router.post("/runs/{run_id}/{framework}/approved-batch/{revision}")
def export_approved_framework_batch(run_id: UUID, framework: str, revision: str,
                                    payload: ApprovedBatchSelection,
                                    owner: str = Depends(require_runner)):
    """Runner-only immutable batch retrieval; framework identity is never inferred."""
    if framework not in ("cypress", "selenium"):
        raise HTTPException(422, "Unsupported approved execution framework")
    return read_framework_batch_for_runner(run_id, payload.scenario_ids, revision, framework)


@router.put("/runs/{run_id}/{framework}/{scenario_id}/approval")
def approve_framework_case(run_id: UUID, framework: str, scenario_id: str,
                           payload: ApprovalInput, owner: str = Depends(require_owner)):
    """Human-owned immutable approval for a specific Cypress or Selenium scenario."""
    if framework not in ("cypress", "selenium"):
        raise HTTPException(422, "Unsupported approved execution framework")
    return approve_case(run_id, owner, scenario_id, payload, framework=framework)



class ApprovedFrameworkReportRequest(ApprovedBatchSelection):
    workflow_run_id: int = Field(gt=0)
    artifact_id: int = Field(gt=0)


@router.post("/runs/{run_id}/{framework}/approved-batch/{revision}/report",
             response_model=VerifiedArtifactReport)
async def approved_framework_batch_report(run_id: UUID, framework: str, revision: str,
        payload: ApprovedFrameworkReportRequest, owner: str = Depends(require_owner)):
    import httpx
    from pydantic import ValidationError
    contract = read_framework_batch_for_runner(run_id, payload.scenario_ids, revision, framework, owner=owner)
    token = os.getenv("GITHUB_ACTIONS_READ_TOKEN")
    if not token:
        raise HTTPException(503, "GitHub evidence retrieval is not configured")
    try:
        pin = Producer.configured()
    except ValidationError:
        raise HTTPException(503, "Configure a trusted browser producer") from None
    if revision != pin.revision or any(s["repository"] != pin.repository.lower() for s in contract["scenarios"]):
        raise HTTPException(422, "Evidence is outside the approved repository or revision")
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
            report = await verified_artifact(client, pin, token, run_id,
                EvidenceSelection(framework=framework, workflow_run_id=payload.workflow_run_id,
                                  artifact_id=payload.artifact_id), contract["scenarios"])
    except (httpx.HTTPError, TimeoutError):
        raise HTTPException(502, "Unable to retrieve GitHub evidence") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    observed = sum(report.producer_reported_outcomes[k] for k in ("passed", "failed"))
    return report.model_copy(update={"generated_test_execution_verified": observed == len(contract["scenarios"])})

