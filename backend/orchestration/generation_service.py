"""Owner-scoped generation with a single locked read of persisted approvals."""
from uuid import UUID
from fastapi import HTTPException
from .service import get_checkpoint, get_run
from .prd_analysis import AnalysisReport
from .review import ReviewRequest, RequirementDecision, review_requirements
from .test_generation import Framework, TestGenerationRequest, TestGenerationReport, generate_tests
from . import storage
from .github_analysis import RepositoryRequest, inspect_public_repository
from .code_traceability import map_requirements_to_code, CodeTraceabilityReport


def generate_for_run(run_id: UUID, owner: str, framework: Framework,
                     evidence: CodeTraceabilityReport | None = None) -> TestGenerationReport:
    # Load the checkpoint through the existing owner authorization boundary.
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    # Hold a row lock until the approved snapshot has been validated and rendered.
    # save_review and run approval also lock this row before writing.
    with storage.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM orchestration_runs WHERE id = %s AND owner_id = %s FOR UPDATE",
                (run_id, owner))
            row = cur.fetchone()
            if row is None:
                raise HTTPException(404, "Run not found")
            if row["status"] not in ("awaiting_approval", "approved"):
                raise HTTPException(409, "Run is not eligible for test generation")
            cur.execute(
                """SELECT r.requirement_id, r.decision, r.reason
                   FROM orchestration_requirement_reviews r
                   WHERE r.run_id = %s ORDER BY r.requirement_id""", (run_id,))
            decisions = [RequirementDecision(
                requirement_id=item["requirement_id"], decision=item["decision"],
                reason=item["reason"]) for item in cur.fetchall()]
            review = ReviewRequest(analysis=analysis, decisions=decisions)
            try:
                report = review_requirements(review)
                if not report.ready_for_generation:
                    raise HTTPException(409, "Persisted requirement approvals are incomplete")
                return generate_tests(TestGenerationRequest(
                    review=review, framework=framework, code_evidence=evidence))
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc


async def read_token(owner: str, repository: str) -> str | None:
    """Read-only token for a repository connected through the GitHub App; None for public reads."""
    from .github_app import READ_CODE, GitHubAppError
    from .github_app_service import repository_token

    try:
        return await repository_token(owner, repository, READ_CODE)
    except GitHubAppError as exc:
        raise HTTPException(502, str(exc)) from None


async def generate_with_verified_repository(run_id: UUID, owner: str, framework: Framework,
                                            repository_request: RepositoryRequest) -> TestGenerationReport:
    """Fetch pinned public GitHub files server-side; never trust client-supplied source evidence."""
    run = get_run(run_id, owner)
    if run.repository and run.repository.casefold() != repository_request.repository.casefold():
        raise HTTPException(409, "Repository does not match the orchestration run")
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    try:
        snapshot = await inspect_public_repository(
            repository_request, await read_token(owner, repository_request.repository))
        evidence = map_requirements_to_code(analysis, snapshot)
        return generate_for_run(run_id, owner, framework, evidence)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
