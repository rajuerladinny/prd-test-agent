"""Strict GitHub Actions provenance receipt checks.

This validates a receipt supplied by a trusted fetcher; it does NOT fetch GitHub,
authenticate its signer, or establish provenance by itself.
"""
from pydantic import BaseModel, ConfigDict, Field
from .evidence_validation import CandidateEvidenceRequest, CandidateEvidenceReport, validate_candidate_evidence


class GitHubRunReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
    workflow_run_id: int = Field(gt=0)
    head_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    event: str
    status: str
    conclusion: str | None = None
    artifact_ids: list[int] = Field(default_factory=list)


class ProvenanceMatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate: CandidateEvidenceRequest
    receipt: GitHubRunReceipt
    expected_repository: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class ProvenanceMatchReport(BaseModel):
    metadata_matches: bool
    provenance_verified: bool = False
    verified_coverage_pct: int = 0
    candidate: CandidateEvidenceReport
    blockers: list[str]


def match_provenance_metadata(request: ProvenanceMatchRequest) -> ProvenanceMatchReport:
    candidate = validate_candidate_evidence(request.candidate)
    receipt = request.receipt
    if receipt.repository.lower() != request.expected_repository.lower():
        raise ValueError("Unexpected workflow repository")
    if receipt.workflow_run_id != request.candidate.workflow_run_id:
        raise ValueError("Workflow run ID mismatch")
    if receipt.head_sha != request.candidate.revision_sha:
        raise ValueError("Workflow revision SHA mismatch")
    if receipt.status != "completed":
        raise ValueError("Workflow is not completed")
    if receipt.conclusion not in ("success", "failure"):
        raise ValueError("Workflow conclusion is not a completed test outcome")
    if receipt.event not in ("pull_request", "push", "workflow_dispatch"):
        raise ValueError("Unsupported workflow event")
    if len(set(receipt.artifact_ids)) != len(receipt.artifact_ids):
        raise ValueError("Duplicate artifact ID")
    if any(item <= 0 for item in receipt.artifact_ids):
        raise ValueError("Invalid artifact ID")
    return ProvenanceMatchReport(
        metadata_matches=True, candidate=candidate,
        blockers=[
            "Receipt is caller supplied; GitHub API provenance has not been independently fetched.",
            "Artifact content, revision binding, and runner identity have not been verified.",
            "Candidate pass/fail counts must not be promoted to observed execution results.",
        ])
