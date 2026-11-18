"""Coverage review never treats plans or skipped templates as execution evidence."""
import unittest
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.scenario_specifications import ReviewedScenario
from backend.orchestration.coverage_review import CoverageReviewRequest, review_coverage
from backend.orchestration.reviewed_code import ReviewedCodeReport


class CoverageReviewTests(unittest.TestCase):
    def setUp(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        review = ReviewRequest(analysis=analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        self.plan = plan_scenarios(ScenarioPlanRequest(review=review))

    def test_unreviewed_candidates_have_gaps_and_zero_verified_coverage(self):
        report = review_coverage(CoverageReviewRequest(plan=self.plan))
        self.assertEqual(report.total_requirements, 1)
        self.assertEqual(report.requirements[0].status, "planned")
        self.assertEqual(report.verified_coverage_pct, 0)
        self.assertFalse(report.ready_for_execution)
        self.assertEqual(report.executable_tests, 0)
        self.assertTrue(report.requirements[0].gaps)

    def test_reviewed_specs_are_not_executable_coverage(self):
        specs = [ReviewedScenario(
            scenario_id=item.scenario_id, kind=item.kind,
            requirement_id=item.requirement_id,
            preconditions="Ready", test_input="valid input",
            expected_result="accepted", application_route="/login",
            selector_notes="data-testid=login", reviewer="QA", approved=True)
            for item in self.plan.scenarios]
        report = review_coverage(CoverageReviewRequest(
            plan=self.plan, specifications=specs))
        self.assertEqual(report.requirements[0].status, "reviewed")
        self.assertEqual(report.reviewed_scenarios, 3)
        self.assertEqual(report.verified_coverage_pct, 0)

    def test_preview_cannot_claim_execution(self):
        code = ReviewedCodeReport(framework="playwright", generated=[],
                                  executable_tests=1, warnings=[])
        with self.assertRaisesRegex(ValueError, "executable"):
            review_coverage(CoverageReviewRequest(plan=self.plan, code=code))

    def test_rejects_code_without_scenario_traceability(self):
        from backend.orchestration.test_generation import GeneratedTest
        code = ReviewedCodeReport(framework="playwright", generated=[
            GeneratedTest(requirement_id="REQ-001", framework="playwright",
                          filename="tests/test.spec.ts", content="test.skip('a', () => {});")],
            warnings=[])
        with self.assertRaisesRegex(ValueError, "scenario IDs"):
            review_coverage(CoverageReviewRequest(plan=self.plan, code=code))


    def test_scenario_linked_scaffolds_are_not_verified_coverage(self):
        from backend.orchestration.test_generation import GeneratedTest
        code = ReviewedCodeReport(framework="playwright", generated=[
            GeneratedTest(requirement_id=item.requirement_id,
                          scenario_id=item.scenario_id, framework="playwright",
                          filename=f"tests/{item.scenario_id}.spec.ts",
                          content="test.skip('review', () => {});")
            for item in self.plan.scenarios], warnings=[])
        result = review_coverage(CoverageReviewRequest(plan=self.plan, code=code))
        self.assertEqual(result.scaffolded_scenarios, 3)
        self.assertEqual(result.verified_coverage_pct, 0)
        self.assertFalse(result.ready_for_execution)

    def test_duplicate_scenario_scaffold_rejected(self):
        from backend.orchestration.test_generation import GeneratedTest
        item = self.plan.scenarios[0]
        generated = GeneratedTest(requirement_id=item.requirement_id,
                                  scenario_id=item.scenario_id, framework="playwright",
                                  filename="tests/a.spec.ts", content="test.skip('a', () => {});")
        code = ReviewedCodeReport(framework="playwright",
                                  generated=[generated, generated], warnings=[])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            review_coverage(CoverageReviewRequest(plan=self.plan, code=code))

if __name__ == "__main__":
    unittest.main()
