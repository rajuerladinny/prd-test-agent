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

    def test_candidate_evidence_is_attached_without_claiming_execution(self):
        from backend.orchestration.code_traceability import map_requirements_to_code
        from backend.orchestration.github_analysis import RepositorySnapshot, SourceFile
        snapshot = RepositorySnapshot(repository="example/project", revision="a" * 40,
            files=[SourceFile(path="src/login.ts", revision="a" * 40,
                              content="function login() { validatePassword(password); }")],
            missing_paths=[])
        evidence = map_requirements_to_code(self.analysis, snapshot)
        result = generate_tests(TestGenerationRequest(review=self.approved,
                             framework="playwright", code_evidence=evidence))
        self.assertIn("src/login.ts", result.generated[0].evidence_paths)
        self.assertFalse(result.generated[0].executable)
        self.assertTrue(result.generated[0].review_required)

    def test_mismatched_evidence_is_rejected(self):
        from backend.orchestration.code_traceability import map_requirements_to_code
        from backend.orchestration.github_analysis import RepositorySnapshot
        evidence = map_requirements_to_code(self.analysis, RepositorySnapshot(
            repository="example/project", revision="a" * 40, files=[], missing_paths=[]))
        evidence.mappings[0].requirement = "Altered requirement"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            generate_tests(TestGenerationRequest(review=self.approved,
                           framework="cypress", code_evidence=evidence))


if __name__ == "__main__":
    unittest.main()
