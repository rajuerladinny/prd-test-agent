"""Framework code previews remain inert even with hostile review notes."""
import unittest
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.reviewed_code import ReviewedCodeRequest, render_reviewed_code


class ReviewedCodeTests(unittest.TestCase):
    def setUp(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        review = ReviewRequest(analysis=analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        self.plan = plan_scenarios(ScenarioPlanRequest(review=review))
        self.specs = [
            ReviewedScenario(scenario_id=scenario.scenario_id,
                kind=scenario.kind, requirement_id=scenario.requirement_id,
                preconditions="App running", test_input='"; process.exit(1); //',
                expected_result="Password required", application_route="/login",
                selector_notes="data-testid=login", reviewer="QA", approved=True)
            for scenario in self.plan.scenarios
        ]

    def test_all_frameworks_are_skipped(self):
        for framework, marker in (
            ("playwright", "test.skip("),
            ("cypress", "it.skip("),
            ("selenium", "@pytest.mark.skip("),
        ):
            with self.subTest(framework=framework):
                report = render_reviewed_code(ReviewedCodeRequest(
                    plan=self.plan, specifications=self.specs, framework=framework))
                self.assertEqual(len(report.generated), 3)
                self.assertEqual(report.executable_tests, 0)
                self.assertTrue(all(marker in test.content for test in report.generated))
                self.assertTrue(all(not test.executable and test.review_required
                                    for test in report.generated))

    def test_unapproved_specification_blocks_code(self):
        self.specs[0].approved = False
        with self.assertRaisesRegex(ValueError, "approval"):
            render_reviewed_code(ReviewedCodeRequest(
                plan=self.plan, specifications=self.specs, framework="playwright"))


if __name__ == "__main__":
    unittest.main()
