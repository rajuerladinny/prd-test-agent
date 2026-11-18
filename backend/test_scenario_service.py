"""Offline persisted scenario planning and reviewed specification tests."""
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from fastapi import HTTPException
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewRequest, RequirementDecision
from backend.orchestration.scenario_planning import plan_scenarios, ScenarioPlanRequest
from backend.orchestration.scenario_service import plan_for_run
from backend.orchestration.scenario_specifications import (
    ReviewedScenario, SpecificationValidationRequest, validate_specifications)


class ScenarioServiceTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        self.run_id = uuid4()

    def db(self, decisions):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"status": "awaiting_approval"}
        cursor.fetchall.return_value = decisions
        db = MagicMock()
        db.__enter__.return_value.cursor.return_value.__enter__.return_value = cursor
        return db, cursor

    @patch("backend.orchestration.scenario_service.storage.connection")
    @patch("backend.orchestration.scenario_service.get_checkpoint")
    def test_run_scoped_planning(self, checkpoint, connection):
        checkpoint.return_value = {"analysis": self.analysis.model_dump()}
        connection.return_value, cursor = self.db([
            {"requirement_id": "REQ-001", "decision": "approved", "reason": None}])
        plan = plan_for_run(self.run_id, "owner-a")
        self.assertEqual(len(plan.scenarios), 3)
        self.assertIn("FOR UPDATE", cursor.execute.call_args_list[0].args[0])
        self.assertEqual(cursor.execute.call_args_list[0].args[1], (self.run_id, "owner-a"))

    @patch("backend.orchestration.scenario_service.storage.connection")
    @patch("backend.orchestration.scenario_service.get_checkpoint")
    def test_missing_approval_blocked(self, checkpoint, connection):
        checkpoint.return_value = {"analysis": self.analysis.model_dump()}
        connection.return_value, _ = self.db([])
        with self.assertRaises(HTTPException) as error:
            plan_for_run(self.run_id, "owner-a")
        self.assertEqual(error.exception.status_code, 409)

    def test_human_specifications_need_explicit_approval(self):
        review = ReviewRequest(analysis=self.analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        plan = plan_scenarios(ScenarioPlanRequest(review=review))
        candidate = plan.scenarios[0]
        spec = ReviewedScenario(scenario_id=candidate.scenario_id,
            kind=candidate.kind, requirement_id=candidate.requirement_id,
            preconditions="App running", test_input="Valid password",
            expected_result="User is authenticated", application_route="/login",
            selector_notes="Use stable data-testid", reviewer="QA reviewer")
        result = validate_specifications(SpecificationValidationRequest(
            plan=plan, specifications=[spec]))
        self.assertFalse(result.ready_for_code_generation)
        spec.approved = True
        result = validate_specifications(SpecificationValidationRequest(
            plan=plan, specifications=[spec]))
        self.assertEqual(len(result.accepted_scenario_ids), 1)
        self.assertFalse(result.ready_for_code_generation)

    def test_specification_identity_mismatch_blocked(self):
        review = ReviewRequest(analysis=self.analysis, decisions=[
            RequirementDecision(requirement_id="REQ-001", decision="approved")])
        plan = plan_scenarios(ScenarioPlanRequest(review=review))
        spec = ReviewedScenario(scenario_id=plan.scenarios[0].scenario_id,
            kind="negative", requirement_id="REQ-001",
            preconditions="App running", test_input="Invalid password",
            expected_result="Rejected", application_route="/login",
            selector_notes="Stable test ID", reviewer="QA", approved=True)
        with self.assertRaisesRegex(ValueError, "match"):
            validate_specifications(SpecificationValidationRequest(
                plan=plan, specifications=[spec]))


if __name__ == "__main__":
    unittest.main()
