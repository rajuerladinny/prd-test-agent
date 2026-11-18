"""Run handoff must reconstruct authoritative plan and code."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.handoff_service import handoff_for_run


class RunHandoffTests(unittest.TestCase):
    def setUp(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        review = ReviewRequest(analysis=analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        self.plan = plan_scenarios(ScenarioPlanRequest(review=review))
        self.specs = [
            ReviewedScenario(scenario_id=item.scenario_id, kind=item.kind,
                             requirement_id=item.requirement_id,
                             preconditions="App ready", test_input="password",
                             expected_result="authenticated", application_route="/login",
                             selector_notes="data-testid=submit", reviewer="QA", approved=True)
            for item in self.plan.scenarios]

    @patch("backend.orchestration.handoff_service.plan_for_run")
    def test_run_bound_handoff(self, planner):
        planner.return_value = self.plan
        run_id = uuid4()
        report = handoff_for_run(run_id, "trusted-team", "playwright", self.specs)
        planner.assert_called_once_with(run_id, "trusted-team")
        self.assertEqual(len(report.artifacts), 3)
        self.assertEqual(report.coverage.scaffolded_scenarios, 3)
        self.assertFalse(report.execution_authorized)
        self.assertEqual(report.executed_tests, 0)

    @patch("backend.orchestration.handoff_service.plan_for_run")
    def test_mismatched_specs_rejected(self, planner):
        planner.return_value = self.plan
        self.specs[0].requirement_id = "REQ-999"
        with self.assertRaisesRegex(ValueError, "match"):
            handoff_for_run(uuid4(), "trusted-team", "cypress", self.specs)


if __name__ == "__main__":
    unittest.main()
