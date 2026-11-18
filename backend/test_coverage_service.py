"""Coverage review must use the server-side run and reject mismatched specs."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.coverage_service import review_for_run


class RunCoverageReviewTests(unittest.TestCase):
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

    @patch("backend.orchestration.coverage_service.plan_for_run")
    def test_authoritative_run_plan(self, planner):
        planner.return_value = self.plan
        run_id = uuid4()
        result = review_for_run(run_id, "trusted-team", self.specs)
        planner.assert_called_once_with(run_id, "trusted-team")
        self.assertEqual(result.reviewed_scenarios, 3)
        self.assertEqual(result.verified_coverage_pct, 0)
        self.assertFalse(result.ready_for_execution)

    @patch("backend.orchestration.coverage_service.plan_for_run")
    def test_rejects_foreign_requirement(self, planner):
        planner.return_value = self.plan
        self.specs[0].requirement_id = "REQ-999"
        with self.assertRaisesRegex(ValueError, "match"):
            review_for_run(uuid4(), "trusted-team", self.specs)

    @patch("backend.orchestration.coverage_service.plan_for_run")
    def test_missing_specs_are_gaps_not_false_coverage(self, planner):
        planner.return_value = self.plan
        result = review_for_run(uuid4(), "trusted-team", [])
        self.assertEqual(result.reviewed_scenarios, 0)
        self.assertEqual(result.requirements[0].status, "planned")
        self.assertTrue(result.requirements[0].gaps)


if __name__ == "__main__":
    unittest.main()
