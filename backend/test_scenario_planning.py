"""Offline scenario-planning tests."""
import unittest
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import ScenarioPlanRequest, plan_scenarios
from backend.orchestration.github_analysis import RepositorySnapshot, SourceFile
from backend.orchestration.code_traceability import map_requirements_to_code


class ScenarioPlanningTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        self.review = ReviewRequest(analysis=self.analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])

    def test_three_non_executable_review_candidates(self):
        result = plan_scenarios(ScenarioPlanRequest(review=self.review))
        self.assertEqual([x.kind for x in result.scenarios],
                         ["positive", "negative", "edge_case"])
        self.assertEqual(result.requirements_planned, 1)
        self.assertEqual(result.executable_scenarios, 0)
        self.assertTrue(all(x.review_required and not x.executable for x in result.scenarios))
        self.assertTrue(all(x.input_data is None and x.expected_result is None
                            for x in result.scenarios))

    def test_unapproved_requirement_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "approved"):
            plan_scenarios(ScenarioPlanRequest(
                review=ReviewRequest(analysis=self.analysis, decisions=[])))

    def test_evidence_paths_are_candidate_only(self):
        snapshot = RepositorySnapshot(repository="example/project", revision="a" * 40,
            files=[SourceFile(path="src/login.ts", revision="a" * 40,
                              content="const login = (password) => password;")], missing_paths=[])
        evidence = map_requirements_to_code(self.analysis, snapshot)
        result = plan_scenarios(ScenarioPlanRequest(review=self.review, code_evidence=evidence))
        self.assertTrue(all("src/login.ts" in x.evidence_paths for x in result.scenarios))
        self.assertEqual(result.executable_scenarios, 0)

    def test_tampered_evidence_is_rejected(self):
        snapshot = RepositorySnapshot(repository="example/project", revision="a" * 40,
                                      files=[], missing_paths=[])
        evidence = map_requirements_to_code(self.analysis, snapshot)
        evidence.mappings[0].requirement = "Different requirement"
        with self.assertRaisesRegex(ValueError, "match"):
            plan_scenarios(ScenarioPlanRequest(review=self.review, code_evidence=evidence))


if __name__ == "__main__":
    unittest.main()
