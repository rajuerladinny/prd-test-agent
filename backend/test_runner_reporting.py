"""Runner adapter and reporting never promote scaffolds to test results."""
import unittest
from backend.orchestration.execution_handoff import HandoffReport, HandoffArtifact
from backend.orchestration.coverage_review import CoverageReviewReport
from backend.orchestration.execution_readiness import ExecutionReadinessReport
from backend.orchestration.runner_adapter import inspect_runner_handoff
from backend.orchestration.preview_reporting import summarize_handoff


class RunnerReportingTests(unittest.TestCase):
    def setUp(self):
        self.handoff = HandoffReport(
            artifacts=[HandoffArtifact(requirement_id="REQ-001", scenario_id="SCN-001",
                                       filename="tests/a.spec.ts", framework="playwright")],
            coverage=CoverageReviewReport(requirements=[], total_requirements=1,
                                          reviewed_scenarios=1, scaffolded_scenarios=1,
                                          warnings=[]),
            readiness=ExecutionReadinessReport(skipped_count=1, blockers=["review"], warnings=[]),
            warnings=[])

    def test_preview_never_dispatches_or_claims_results(self):
        decision = inspect_runner_handoff(self.handoff, "playwright")
        self.assertFalse(decision.can_dispatch)
        self.assertFalse(decision.accepted)
        summary = summarize_handoff(self.handoff)
        self.assertEqual(summary.skipped_artifacts, 1)
        self.assertEqual(summary.passed_tests, 0)
        self.assertEqual(summary.failed_tests, 0)
        self.assertEqual(summary.report_kind, "unexecuted_preview")

    def test_mixed_framework_rejected(self):
        with self.assertRaisesRegex(ValueError, "framework"):
            inspect_runner_handoff(self.handoff, "cypress")

    def test_execution_claims_rejected(self):
        self.handoff.executed_tests = 1
        with self.assertRaisesRegex(ValueError, "execution"):
            summarize_handoff(self.handoff)
        with self.assertRaisesRegex(ValueError, "authorization"):
            inspect_runner_handoff(self.handoff, "playwright")


if __name__ == "__main__":
    unittest.main()
