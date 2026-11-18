"""Run-bound code preview refuses client-supplied plans and incomplete approvals."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.reviewed_code_service import render_for_run


class RunReviewedCodeTests(unittest.TestCase):
    def setUp(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        review = ReviewRequest(analysis=analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        self.plan = plan_scenarios(ScenarioPlanRequest(review=review))
        self.specs = [
            ReviewedScenario(scenario_id=item.scenario_id,
                requirement_id=item.requirement_id, kind=item.kind,
                preconditions="App running", test_input="Password",
                expected_result="Access granted", application_route="/login",
                selector_notes="data-testid=submit", reviewer="QA", approved=True)
            for item in self.plan.scenarios]

    @patch("backend.orchestration.reviewed_code_service.plan_for_run")
    def test_plan_is_reloaded_from_owner_scoped_run(self, planner):
        planner.return_value = self.plan
        run_id = uuid4()
        report = render_for_run(run_id, "trusted-team", "playwright", self.specs)
        planner.assert_called_once_with(run_id, "trusted-team")
        self.assertEqual(len(report.generated), 3)
        self.assertEqual(report.executable_tests, 0)

    @patch("backend.orchestration.reviewed_code_service.plan_for_run")
    def test_rejects_spec_for_other_run(self, planner):
        planner.return_value = self.plan
        self.specs[0].requirement_id = "REQ-999"
        with self.assertRaisesRegex(ValueError, "match"):
            render_for_run(uuid4(), "trusted-team", "cypress", self.specs)

    @patch("backend.orchestration.reviewed_code_service.plan_for_run")
    def test_refuses_incomplete_specification_set(self, planner):
        planner.return_value = self.plan
        with self.assertRaisesRegex(ValueError, "approval"):
            render_for_run(uuid4(), "trusted-team", "selenium", self.specs[:1])


if __name__ == "__main__":
    unittest.main()
