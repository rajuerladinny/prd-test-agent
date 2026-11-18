"""Run-scoped reporting and runner inspection cannot accept client handoff data."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.router import (
    RunHandoffRequest, inspect_run_handoff, preview_run_handoff_report)


class RunReportingTests(unittest.TestCase):
    def setUp(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        review = ReviewRequest(analysis=analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        self.plan = plan_scenarios(ScenarioPlanRequest(review=review))
        self.payload = RunHandoffRequest(
            framework="playwright", specifications=[
                ReviewedScenario(scenario_id=s.scenario_id, requirement_id=s.requirement_id,
                                 kind=s.kind, preconditions="App ready",
                                 test_input="password", expected_result="authenticated",
                                 application_route="/login", selector_notes="data-testid=submit",
                                 reviewer="QA", approved=True)
                for s in self.plan.scenarios])

    @patch("backend.orchestration.handoff_service.plan_for_run")
    def test_run_report_has_no_observed_results(self, planner):
        planner.return_value = self.plan
        run_id = uuid4()
        result = preview_run_handoff_report(run_id, self.payload, owner="trusted-team")
        planner.assert_called_once_with(run_id, "trusted-team")
        self.assertEqual(result.skipped_artifacts, 3)
        self.assertEqual(result.executed_tests, 0)
        self.assertEqual(result.passed_tests, 0)
        self.assertEqual(result.verified_coverage_pct, 0)

    @patch("backend.orchestration.handoff_service.plan_for_run")
    def test_run_inspection_never_dispatches(self, planner):
        planner.return_value = self.plan
        result = inspect_run_handoff(uuid4(), self.payload, owner="trusted-team")
        self.assertFalse(result.can_dispatch)
        self.assertEqual(len(result.scenario_ids), 3)

    @patch("backend.orchestration.handoff_service.plan_for_run")
    def test_foreign_scenario_is_rejected(self, planner):
        from fastapi import HTTPException
        planner.return_value = self.plan
        self.payload.specifications[0].scenario_id = "SCN-FOREIGN"
        with self.assertRaises(HTTPException) as ctx:
            preview_run_handoff_report(uuid4(), self.payload, owner="trusted-team")
        self.assertEqual(ctx.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
