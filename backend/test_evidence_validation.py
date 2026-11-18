"""Candidate result validation does not establish execution provenance."""
import unittest
from pydantic import ValidationError
from backend.orchestration.execution_handoff import HandoffReport, HandoffArtifact
from backend.orchestration.coverage_review import CoverageReviewReport
from backend.orchestration.execution_readiness import ExecutionReadinessReport
from backend.orchestration.evidence_validation import (
    CandidateEvidenceRequest, CandidateResult, validate_candidate_evidence)


class CandidateEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.handoff = HandoffReport(
            artifacts=[HandoffArtifact(requirement_id="REQ-001", scenario_id="SCN-001",
                                       filename="tests/a.spec.ts", framework="playwright")],
            coverage=CoverageReviewReport(requirements=[], total_requirements=1,
                                          reviewed_scenarios=1, scaffolded_scenarios=1,
                                          warnings=[]),
            readiness=ExecutionReadinessReport(skipped_count=1, blockers=["review"], warnings=[]),
            warnings=[])

    def request(self, results):
        return CandidateEvidenceRequest(
            handoff=self.handoff, results=results,
            revision_sha="a" * 40, workflow_run_id=123, framework="playwright")

    def test_candidate_pass_is_never_verified(self):
        report = validate_candidate_evidence(self.request([
            CandidateResult(scenario_id="SCN-001", requirement_id="REQ-001",
                            outcome="passed", evidence_ref="artifact/123")]))
        self.assertEqual(report.passed_candidates, 1)
        self.assertFalse(report.provenance_verified)
        self.assertEqual(report.verified_coverage_pct, 0)
        self.assertFalse(report.execution_authorized)

    def test_duplicate_result_rejected(self):
        row = CandidateResult(scenario_id="SCN-001", requirement_id="REQ-001", outcome="passed")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_candidate_evidence(self.request([row, row]))

    def test_unknown_scenario_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            validate_candidate_evidence(self.request([
                CandidateResult(scenario_id="SCN-999", requirement_id="REQ-001", outcome="failed")]))

    def test_framework_mismatch_rejected(self):
        request = self.request([])
        request.framework = "selenium"
        with self.assertRaisesRegex(ValueError, "Framework"):
            validate_candidate_evidence(request)

    def test_invalid_revision_rejected(self):
        with self.assertRaises(ValidationError):
            CandidateEvidenceRequest(
                handoff=self.handoff, results=[], revision_sha="main",
                workflow_run_id=123, framework="playwright")


if __name__ == "__main__":
    unittest.main()
