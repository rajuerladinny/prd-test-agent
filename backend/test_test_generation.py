"""Offline framework scaffold and approval-gate tests."""
import unittest
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.test_generation import TestGenerationRequest, generate_tests


class TestGenerationTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_prd("## Acceptance criteria\n- Login requires password\n- Logout clears session")
        self.approved = ReviewRequest(
            analysis=self.analysis,
            decisions=[RequirementDecision(requirement_id=item.id, decision="approved")
                       for item in self.analysis.requirements])

    def test_all_frameworks_generate_skipped_scaffolds(self):
        for framework, marker in (
            ("playwright", "test.skip("),
            ("cypress", "it.skip("),
            ("selenium", "@pytest.mark.skip("),
        ):
            with self.subTest(framework=framework):
                result = generate_tests(TestGenerationRequest(review=self.approved, framework=framework))
                self.assertTrue(result.generation_ready)
                self.assertEqual(len(result.generated), 2)
                self.assertTrue(all(marker in item.content for item in result.generated))
                self.assertTrue(all(not item.executable and item.review_required for item in result.generated))

    def test_missing_approval_blocks_generation(self):
        review = ReviewRequest(analysis=self.analysis, decisions=[])
        with self.assertRaisesRegex(ValueError, "approved"):
            generate_tests(TestGenerationRequest(review=review, framework="playwright"))

    def test_ambiguous_requirement_blocks_generation_even_if_approved(self):
        analysis = analyze_prd("## Acceptance criteria\n- Login is fast")
        review = ReviewRequest(analysis=analysis,
                               decisions=[RequirementDecision(requirement_id="REQ-001", decision="approved")])
        with self.assertRaises(ValueError):
            generate_tests(TestGenerationRequest(review=review, framework="cypress"))

    def test_rejection_blocks_generation(self):
        review = ReviewRequest(
            analysis=self.analysis,
            decisions=[RequirementDecision(requirement_id="REQ-001", decision="rejected",
                                           reason="Out of scope")])
        with self.assertRaises(ValueError):
            generate_tests(TestGenerationRequest(review=review, framework="selenium"))


if __name__ == "__main__":
    unittest.main()
