"""Execution handoff is traceable but always inert."""
import unittest
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.reviewed_code import ReviewedCodeRequest, render_reviewed_code
from backend.orchestration.execution_handoff import HandoffRequest, build_handoff


class ExecutionHandoffTests(unittest.TestCase):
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

    def test_all_frameworks_generate_inert_traceable_handoff(self):
        for framework in ("playwright", "cypress", "selenium"):
            with self.subTest(framework=framework):
                code = render_reviewed_code(ReviewedCodeRequest(
                    plan=self.plan, specifications=self.specs, framework=framework))
                report = build_handoff(HandoffRequest(
                    plan=self.plan, specifications=self.specs, code=code))
                self.assertEqual(len(report.artifacts), 3)
                self.assertEqual(report.coverage.scaffolded_scenarios, 3)
                self.assertFalse(report.execution_authorized)
                self.assertEqual(report.executed_tests, 0)
                self.assertFalse(report.readiness.ready)
                self.assertEqual(report.coverage.verified_coverage_pct, 0)


if __name__ == "__main__":
    unittest.main()
