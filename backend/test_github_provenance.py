"""GitHub metadata matching is not authenticated provenance verification."""
import unittest
from backend.orchestration.execution_handoff import HandoffReport, HandoffArtifact
from backend.orchestration.coverage_review import CoverageReviewReport
from backend.orchestration.execution_readiness import ExecutionReadinessReport
from backend.orchestration.evidence_validation import CandidateEvidenceRequest, CandidateResult
from backend.orchestration.github_provenance import (
    GitHubRunReceipt, ProvenanceMatchRequest, match_provenance_metadata)


class ProvenanceMatchingTests(unittest.TestCase):
    def setUp(self):
        handoff = HandoffReport(
            artifacts=[HandoffArtifact(requirement_id="REQ-001", scenario_id="SCN-001",
                                       filename="tests/a.spec.ts", framework="playwright")],
            coverage=CoverageReviewReport(requirements=[], total_requirements=1,
                                          reviewed_scenarios=1, scaffolded_scenarios=1,
                                          warnings=[]),
            readiness=ExecutionReadinessReport(skipped_count=1, blockers=["review"], warnings=[]),
            warnings=[])
        self.candidate = CandidateEvidenceRequest(
            handoff=handoff, results=[CandidateResult(
                scenario_id="SCN-001", requirement_id="REQ-001", outcome="passed")],
            revision_sha="a" * 40, workflow_run_id=123, framework="playwright")
        self.receipt = GitHubRunReceipt(
            repository="example/project", workflow_run_id=123, head_sha="a" * 40,
            event="push", status="completed", conclusion="success", artifact_ids=[42])

    def match(self):
        return match_provenance_metadata(ProvenanceMatchRequest(
            candidate=self.candidate, receipt=self.receipt,
            expected_repository="example/project"))

    def test_matching_metadata_stays_unverified(self):
        report = self.match()
        self.assertTrue(report.metadata_matches)
        self.assertFalse(report.provenance_verified)
        self.assertEqual(report.verified_coverage_pct, 0)
        self.assertEqual(report.candidate.passed_candidates, 1)

    def test_revision_mismatch_rejected(self):
        self.receipt.head_sha = "b" * 40
        with self.assertRaisesRegex(ValueError, "revision"):
            self.match()

    def test_run_id_mismatch_rejected(self):
        self.receipt.workflow_run_id = 456
        with self.assertRaisesRegex(ValueError, "run ID"):
            self.match()

    def test_foreign_repository_rejected(self):
        self.receipt.repository = "attacker/project"
        with self.assertRaisesRegex(ValueError, "repository"):
            self.match()

    def test_pending_workflow_rejected(self):
        self.receipt.status = "in_progress"
        with self.assertRaisesRegex(ValueError, "completed"):
            self.match()

    def test_duplicate_artifacts_rejected(self):
        self.receipt.artifact_ids = [42, 42]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.match()


if __name__ == "__main__":
    unittest.main()
