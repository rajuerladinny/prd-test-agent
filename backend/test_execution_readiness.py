"""Execution readiness audit must never mistake skipped scaffolds for coverage."""
import unittest
from pydantic import ValidationError
from backend.orchestration.reviewed_code import ReviewedCodeReport
from backend.orchestration.test_generation import GeneratedTest
from backend.orchestration.execution_readiness import (
    ExecutionReadinessRequest, audit_execution_readiness)


class ExecutionReadinessTests(unittest.TestCase):
    def test_skipped_playwright_code_is_blocked(self):
        report = ReviewedCodeReport(framework="playwright", generated=[
            GeneratedTest(requirement_id="REQ-001", framework="playwright",
                          filename="tests/req_001.spec.ts",
                          content="test.skip('case', async () => {});")],
            warnings=[])
        result = audit_execution_readiness(ExecutionReadinessRequest(report=report))
        self.assertFalse(result.ready)
        self.assertEqual(result.skipped_count, 1)
        self.assertEqual(result.executable_count, 0)
        self.assertTrue(result.blockers)

    def test_claimed_executable_report_is_rejected(self):
        report = ReviewedCodeReport(framework="selenium", generated=[],
                                    executable_tests=1, warnings=[])
        with self.assertRaisesRegex(ValueError, "claims executable"):
            audit_execution_readiness(ExecutionReadinessRequest(report=report))

    def test_missing_skip_marker_is_rejected(self):
        report = ReviewedCodeReport(framework="cypress", generated=[
            GeneratedTest(requirement_id="REQ-001", framework="cypress",
                          filename="cypress/e2e/req.cy.ts", content="it('unsafe', () => {});")],
            warnings=[])
        with self.assertRaisesRegex(ValueError, "skip marker"):
            audit_execution_readiness(ExecutionReadinessRequest(report=report))

    def test_duplicate_filename_is_rejected(self):
        test = GeneratedTest(requirement_id="REQ-001", framework="playwright",
                             filename="tests/a.spec.ts", content="test.skip('a', () => {});")
        report = ReviewedCodeReport(framework="playwright", generated=[test, test],
                                    warnings=[])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit_execution_readiness(ExecutionReadinessRequest(report=report))


if __name__ == "__main__":
    unittest.main()
