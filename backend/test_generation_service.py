"""Persisted approval generation tests with mocked owner-scoped storage."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
from backend.orchestration.generation_service import generate_for_run
from backend.orchestration.prd_analysis import analyze_prd
from backend.orchestration.review import ReviewReport, TraceabilityRow
from backend.orchestration.state import RunStatus


class GenerationServiceTests(unittest.TestCase):
    def setUp(self):
        self.run_id = uuid4()
        self.analysis = analyze_prd("## Acceptance criteria\n- Login requires password")
        self.checkpoint = {"analysis": self.analysis.model_dump()}
        self.run = type("Run", (), {"status": RunStatus.AWAITING_APPROVAL})()
        self.review = ReviewReport(rows=[
            TraceabilityRow(requirement_id="REQ-001", source_line=2,
                            requirement="Login requires password", review_status="approved")],
            ready_for_generation=True, approved_count=1, pending_count=0)

    @patch("backend.orchestration.generation_service.read_review")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    @patch("backend.orchestration.generation_service.get_run")
    def test_persisted_review_is_required(self, get_run, get_checkpoint, read_review):
        get_run.return_value = self.run
        get_checkpoint.return_value = self.checkpoint
        read_review.return_value = self.review
        result = generate_for_run(self.run_id, "owner-a", "playwright")
        self.assertEqual(len(result.generated), 1)
        get_run.assert_called_once_with(self.run_id, "owner-a")
        get_checkpoint.assert_called_once_with(self.run_id, "owner-a")
        read_review.assert_called_once_with(self.run_id, "owner-a")

    @patch("backend.orchestration.generation_service.read_review")
    @patch("backend.orchestration.generation_service.get_checkpoint")
    @patch("backend.orchestration.generation_service.get_run")
    def test_pending_review_is_blocked(self, get_run, get_checkpoint, read_review):
        get_run.return_value = self.run
        get_checkpoint.return_value = self.checkpoint
        self.review.ready_for_generation = False
        read_review.return_value = self.review
        with self.assertRaises(HTTPException) as raised:
            generate_for_run(self.run_id, "owner-a", "selenium")
        self.assertEqual(raised.exception.status_code, 409)

    @patch("backend.orchestration.generation_service.get_run")
    def test_ineligible_run_is_blocked(self, get_run):
        get_run.return_value = type("Run", (), {"status": RunStatus.REJECTED})()
        with self.assertRaises(HTTPException) as raised:
            generate_for_run(self.run_id, "owner-a", "cypress")
        self.assertEqual(raised.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
