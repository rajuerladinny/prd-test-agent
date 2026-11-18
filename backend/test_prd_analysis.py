"""PRD analysis agent tests."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import app
from backend.orchestration.graph import graph
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision, review_requirements


class PrdAnalysisTests(unittest.TestCase):
    def test_source_traceability_and_stable_ids(self):
        report = analyze_prd("# Login\n## Acceptance criteria\n- Login succeeds\n- Invalid password shows error\n## Notes\n- Not a criterion")
        self.assertEqual([r.id for r in report.requirements], ["REQ-001", "REQ-002"])
        self.assertEqual([r.source_line for r in report.requirements], [3, 4])
        self.assertEqual(report.total, 2)
        self.assertTrue(report.coverage_ready)

    def test_ambiguous_language_is_flagged_not_invented(self):
        report = analyze_prd("## Acceptance criteria\n- Page loads quickly\n- Login works")
        self.assertFalse(report.coverage_ready)
        self.assertEqual(report.requirements[0].ambiguity_flags, ["vague_quality"])
        self.assertFalse(report.requirements[0].testable)
        self.assertTrue(report.requirements[1].testable)
        self.assertEqual(len(report.questions), 1)

    def test_graph_contains_structured_report(self):
        result = graph.invoke({"prd": "## Acceptance criteria\n- Login succeeds"})
        self.assertEqual(result["analysis"]["requirements"][0]["id"], "REQ-001")
        self.assertEqual(result["requirements"], ["Login succeeds"])

    def test_preview_api_requires_auth_and_returns_traceability(self):
        client = TestClient(app)
        payload = {"prd": "## Acceptance criteria\n- Login succeeds"}
        with patch.dict("os.environ", {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_API_TOKEN": "secret"}):
            self.assertEqual(client.post("/api/orchestration/analysis", json=payload).status_code, 401)
            response = client.post("/api/orchestration/analysis", json=payload, headers={"Authorization": "Bearer secret"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["requirements"][0]["source_line"], 2)
            invalid = client.post("/api/orchestration/analysis", json={"prd": "No criteria"}, headers={"Authorization": "Bearer secret"})
            self.assertEqual(invalid.status_code, 422)

    def test_context_sections_are_evidence_not_new_requirements(self):
        prd = ("# Feature\n## User stories\n- As a user I can sign in"
               "\n## Business rules\n- Lock account after five failures"
               "\n## Edge cases\n- Expired session"
               "\n## Negative scenarios\n- Incorrect password"
               "\n## Acceptance criteria\n- Valid login succeeds")
        report = analyze_prd(prd)
        self.assertEqual(report.total, 1)
        self.assertEqual([item.kind for item in report.context],
                         ["user_story", "business_rule", "edge_case", "negative_scenario"])
        self.assertEqual(report.context[0].source_line, 3)
        self.assertEqual(report.requirements[0].source_line, 11)

    def test_review_gate_and_traceability(self):
        analysis = analyze_prd("## Acceptance criteria\\n- Login succeeds\\n- Logout succeeds")
        partial = review_requirements(ReviewRequest(
            analysis=analysis,
            decisions=[RequirementDecision(requirement_id="REQ-001", decision="approved")],
        ))
        self.assertFalse(partial.ready_for_generation)
        self.assertEqual(partial.pending_count, 1)
        self.assertEqual(partial.rows[0].test_case_ids, [])
        complete = review_requirements(ReviewRequest(
            analysis=analysis,
            decisions=[RequirementDecision(requirement_id=item.id, decision="approved")
                       for item in analysis.requirements],
        ))
        self.assertTrue(complete.ready_for_generation)

    def test_review_rejects_unknown_and_duplicate_ids(self):
        analysis = analyze_prd("## Acceptance criteria\\n- Login succeeds")
        for decisions in [
            [RequirementDecision(requirement_id="REQ-999", decision="approved")],
            [RequirementDecision(requirement_id="REQ-001", decision="approved")] * 2,
        ]:
            with self.assertRaises(ValueError):
                review_requirements(ReviewRequest(analysis=analysis, decisions=decisions))

    def test_review_endpoint_is_authenticated(self):
        client = TestClient(app)
        analysis = analyze_prd("## Acceptance criteria\\n- Login succeeds")
        payload = {"analysis": analysis.model_dump(mode="json"),
                   "decisions": [{"requirement_id": "REQ-001", "decision": "approved"}]}
        with patch.dict("os.environ", {"ENABLE_ORCHESTRATION": "true", "ORCHESTRATION_API_TOKEN": "secret"}):
            self.assertEqual(client.post("/api/orchestration/analysis/review", json=payload).status_code, 401)
            response = client.post("/api/orchestration/analysis/review", json=payload,
                                   headers={"Authorization": "Bearer secret"})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["ready_for_generation"])

    def test_duplicate_or_missing_criteria_rejected(self):
        for text in ["# No criteria", "## Acceptance criteria\n- Same\n- Same"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                analyze_prd(text)


if __name__ == "__main__":
    unittest.main()
